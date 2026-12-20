from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.analytics import (
    GoldAgencyPerformanceSummary,
    GoldCreatorEarningsSummary,
    GoldPlatformOverviewSummary,
    GoldSubmissionAuthenticity,
    VideoMetricSnapshot,
)
from app.models.campaigns import Campaign, CampaignApplication, CampaignMember
from app.models.enums import (
    AbuseReportStatus,
    AgencyVerificationStatus,
    AnalyticsDataMode,
    ApplicationStatus,
    CampaignMemberStatus,
    CampaignStatus,
    MetricVerificationStatus,
    OutboxStatus,
    SubmissionStatus,
    UserStatus,
)
from app.models.identity import Organization, User
from app.models.platform import AbuseReport, OutboxEvent
from app.models.submissions import VideoSubmission


def _metric(
    *,
    key: str,
    label: str,
    value: float | None,
    calculation: str,
    data_source: str,
    period: str = "all_time",
    freshness: datetime | None = None,
    unavailable_reason: str | None = None,
) -> dict:
    ts = (freshness or datetime.now(UTC)).isoformat()
    return {
        "key": key,
        "label": label,
        "value": value,
        "calculation": calculation,
        "data_source": data_source,
        "period": period,
        "freshness": ts,
        "status": "ok" if value is not None else "unavailable",
        "unavailable_reason": unavailable_reason,
    }


def _latest_approved_views(
    db: Session,
    *,
    submission_ids: list[UUID],
) -> tuple[float | None, int, datetime | None]:
    """Compute total views using ONLY the latest valid snapshot per approved video.

    Never sums historical snapshots and never coerces missing observations to zero.
    Returns (total_views_or_none, tracked_video_count, freshest_timestamp_or_none).
    """
    if not submission_ids:
        return None, 0, None

    latest_per_sub: dict[UUID, VideoMetricSnapshot] = {}
    rows = db.scalars(
        select(VideoMetricSnapshot)
        .where(
            VideoMetricSnapshot.submission_id.in_(submission_ids),
            VideoMetricSnapshot.metric_name == "views",
            VideoMetricSnapshot.metric_value.is_not(None),
            VideoMetricSnapshot.verification_status.in_(
                (
                    MetricVerificationStatus.API_VERIFIED.value,
                    MetricVerificationStatus.ADMIN_VERIFIED.value,
                )
            ),
        )
        .order_by(VideoMetricSnapshot.captured_at.desc())
    ).all()

    for snap in rows:
        if snap.submission_id not in latest_per_sub:
            latest_per_sub[snap.submission_id] = snap

    if not latest_per_sub:
        return None, 0, None

    total = sum(
        (Decimal(str(s.metric_value)) for s in latest_per_sub.values() if s.metric_value is not None),
        start=Decimal(0),
    )
    freshest = max(s.captured_at for s in latest_per_sub.values())
    return float(total), len(latest_per_sub), freshest


def _serialize_float(val: Decimal | None) -> float | None:
    return float(val) if val is not None else None


def _compute_monthly_views_trend(
    db: Session,
    *,
    data_mode: str,
    submission_ids: list[UUID],
) -> list[dict]:
    """Compute monthly views series using ONLY the latest valid snapshot per submission per month."""
    if not submission_ids:
        return []
    allowed_statuses = (
        (MetricVerificationStatus.DEMO_ONLY.value,)
        if data_mode == AnalyticsDataMode.DEMO.value
        else (
            MetricVerificationStatus.API_VERIFIED.value,
            MetricVerificationStatus.ADMIN_VERIFIED.value,
        )
    )
    rows = db.scalars(
        select(VideoMetricSnapshot)
        .where(
            VideoMetricSnapshot.submission_id.in_(submission_ids),
            VideoMetricSnapshot.metric_name == "views",
            VideoMetricSnapshot.metric_value.is_not(None),
            VideoMetricSnapshot.verification_status.in_(allowed_statuses),
        )
        .order_by(VideoMetricSnapshot.captured_at.desc())
    ).all()

    latest_by_month_sub: dict[tuple[str, UUID], VideoMetricSnapshot] = {}
    for snap in rows:
        month_key = snap.captured_at.strftime("%Y-%m")
        key = (month_key, snap.submission_id)
        if key not in latest_by_month_sub:
            latest_by_month_sub[key] = snap

    months: dict[str, list[Decimal]] = {}
    for (month_key, _sub_id), snap in latest_by_month_sub.items():
        if snap.metric_value is not None:
            months.setdefault(month_key, []).append(Decimal(str(snap.metric_value)))

    result: list[dict] = []
    for month_key in sorted(months.keys())[-6:]:
        dt = datetime.strptime(month_key, "%Y-%m")
        result.append(
            {
                "month": month_key,
                "label": dt.strftime("%b %Y"),
                "views": float(sum(months[month_key], start=Decimal(0))),
                "tracked_videos": len(months[month_key]),
            }
        )
    return result


def _compute_platform_breakdown(auth_rows: list[dict]) -> list[dict]:
    buckets: dict[str, dict] = {}
    for row in auth_rows:
        p = row["platform"]
        entry = buckets.setdefault(
            p,
            {
                "platform": p,
                "submissions": 0,
                "eligible_submissions": 0,
                "views": None,
                "likes": None,
                "comments": None,
                "shares": None,
            },
        )
        entry["submissions"] += 1
        if row["authenticity_status"] == "eligible":
            entry["eligible_submissions"] += 1
        for k in ("views", "likes", "comments", "shares"):
            val = row.get(f"latest_{k}")
            if val is not None:
                entry[k] = (entry[k] or 0.0) + float(val)
    return sorted(buckets.values(), key=lambda x: -(x["views"] or 0.0))


def _serialize_authenticity_rows(
    db: Session,
    *,
    data_mode: str,
    creator_user_id: UUID | None = None,
    organization_ids: tuple[UUID, ...] | None = None,
    limit: int = 20,
) -> list[dict]:
    query = (
        select(GoldSubmissionAuthenticity, Campaign.title)
        .join(Campaign, Campaign.id == GoldSubmissionAuthenticity.campaign_id)
        .where(GoldSubmissionAuthenticity.data_mode == data_mode)
    )
    if creator_user_id is not None:
        query = query.where(GoldSubmissionAuthenticity.creator_user_id == creator_user_id)
    if organization_ids is not None:
        query = query.where(GoldSubmissionAuthenticity.organization_id.in_(organization_ids))
    rows = db.execute(
        query.order_by(GoldSubmissionAuthenticity.calculated_at.desc()).limit(limit)
    ).all()
    return [
        {
            "submission_id": str(rec.submission_id),
            "campaign_title": title,
            "platform": rec.platform,
            "data_mode": rec.data_mode,
            "authenticity_status": rec.authenticity_status,
            "checks": {
                "submission_approved": rec.check_submission_approved,
                "ownership_verified": rec.check_ownership_verified,
                "trusted_metric_source": rec.check_trusted_metric_source,
                "account_and_campaign_clean": rec.check_account_and_campaign_clean,
                "anomaly_clear": rec.check_anomaly_clear,
            },
            "hold_reasons": rec.hold_reasons or [],
            "latest_views": _serialize_float(rec.latest_views),
            "latest_likes": _serialize_float(rec.latest_likes),
            "latest_comments": _serialize_float(rec.latest_comments),
            "latest_shares": _serialize_float(rec.latest_shares),
            "engagement_rate_pct": _serialize_float(rec.engagement_rate_pct),
            "views_growth_pct": _serialize_float(rec.views_growth_pct),
            "currency": rec.currency,
            "gross_estimated_amount": _serialize_float(rec.gross_estimated_amount),
            "eligible_amount": _serialize_float(rec.eligible_amount),
            "verification_source": rec.verification_source,
            "snapshot_freshness_at": (
                rec.snapshot_freshness_at.isoformat() if rec.snapshot_freshness_at else None
            ),
        }
        for rec, title in rows
    ]


def _resolve_admin_gold(db: Session) -> tuple[GoldPlatformOverviewSummary | None, str, bool]:
    settings = get_settings()
    prod = db.scalar(
        select(GoldPlatformOverviewSummary).where(
            GoldPlatformOverviewSummary.data_mode == AnalyticsDataMode.PROD.value
        )
    )
    if prod is not None and prod.tracked_submissions > 0:
        return prod, AnalyticsDataMode.PROD.value, False
    if settings.dashboard_allow_demo_data:
        demo = db.scalar(
            select(GoldPlatformOverviewSummary).where(
                GoldPlatformOverviewSummary.data_mode == AnalyticsDataMode.DEMO.value
            )
        )
        if demo is not None and demo.tracked_submissions > 0:
            return demo, AnalyticsDataMode.DEMO.value, True
    return prod, AnalyticsDataMode.PROD.value, False


def _resolve_agency_gold(
    db: Session,
    *,
    organization_ids: tuple[UUID, ...],
) -> tuple[list[GoldAgencyPerformanceSummary], str, bool]:
    settings = get_settings()
    prod_rows = list(
        db.scalars(
            select(GoldAgencyPerformanceSummary).where(
                GoldAgencyPerformanceSummary.organization_id.in_(organization_ids),
                GoldAgencyPerformanceSummary.data_mode == AnalyticsDataMode.PROD.value,
            )
        ).all()
    )
    if prod_rows:
        return prod_rows, AnalyticsDataMode.PROD.value, False
    if settings.dashboard_allow_demo_data:
        demo_rows = list(
            db.scalars(
                select(GoldAgencyPerformanceSummary).where(
                    GoldAgencyPerformanceSummary.data_mode == AnalyticsDataMode.DEMO.value
                )
            ).all()
        )
        if demo_rows:
            return demo_rows, AnalyticsDataMode.DEMO.value, True
    return [], AnalyticsDataMode.PROD.value, False


def _resolve_creator_gold(
    db: Session,
    *,
    creator_user_id: UUID,
) -> tuple[GoldCreatorEarningsSummary | None, str, bool]:
    settings = get_settings()
    prod = db.scalar(
        select(GoldCreatorEarningsSummary).where(
            GoldCreatorEarningsSummary.creator_user_id == creator_user_id,
            GoldCreatorEarningsSummary.data_mode == AnalyticsDataMode.PROD.value,
        )
    )
    if prod is not None:
        return prod, AnalyticsDataMode.PROD.value, False
    if settings.dashboard_allow_demo_data:
        demo = db.scalar(
            select(GoldCreatorEarningsSummary)
            .where(GoldCreatorEarningsSummary.data_mode == AnalyticsDataMode.DEMO.value)
            .order_by(GoldCreatorEarningsSummary.eligible_submissions.desc())
        )
        if demo is not None:
            return demo, AnalyticsDataMode.DEMO.value, True
    return None, AnalyticsDataMode.PROD.value, False


def get_agency_dashboard(db: Session, *, organization_ids: tuple[UUID, ...]) -> dict:
    now = datetime.now(UTC)
    if not organization_ids:
        return {"metrics": [], "generated_at": now.isoformat(), "organization_scoped": True}

    active_campaigns = (
        db.scalar(
            select(func.count())
            .select_from(Campaign)
            .where(
                Campaign.organization_id.in_(organization_ids),
                Campaign.status.in_((CampaignStatus.PUBLISHED.value, CampaignStatus.ACTIVE.value)),
            )
        )
        or 0
    )
    draft_campaigns = (
        db.scalar(
            select(func.count())
            .select_from(Campaign)
            .where(
                Campaign.organization_id.in_(organization_ids),
                Campaign.status == CampaignStatus.DRAFT.value,
            )
        )
        or 0
    )
    total_apps = (
        db.scalar(
            select(func.count())
            .select_from(CampaignApplication)
            .where(CampaignApplication.organization_id.in_(organization_ids))
        )
        or 0
    )
    pending_apps = (
        db.scalar(
            select(func.count())
            .select_from(CampaignApplication)
            .where(
                CampaignApplication.organization_id.in_(organization_ids),
                CampaignApplication.status == ApplicationStatus.PENDING.value,
            )
        )
        or 0
    )
    accepted_creators = (
        db.scalar(
            select(func.count())
            .select_from(CampaignMember)
            .where(CampaignMember.organization_id.in_(organization_ids))
        )
        or 0
    )
    awaiting_review = (
        db.scalar(
            select(func.count())
            .select_from(VideoSubmission)
            .where(
                VideoSubmission.organization_id.in_(organization_ids),
                VideoSubmission.status.in_(
                    (SubmissionStatus.SUBMITTED.value, SubmissionStatus.UNDER_REVIEW.value)
                ),
            )
        )
        or 0
    )
    total_submissions = (
        db.scalar(
            select(func.count())
            .select_from(VideoSubmission)
            .where(VideoSubmission.organization_id.in_(organization_ids))
        )
        or 0
    )
    rejected_submissions = (
        db.scalar(
            select(func.count())
            .select_from(VideoSubmission)
            .where(
                VideoSubmission.organization_id.in_(organization_ids),
                VideoSubmission.status == SubmissionStatus.REJECTED.value,
            )
        )
        or 0
    )
    approved_ids = list(
        db.scalars(
            select(VideoSubmission.id).where(
                VideoSubmission.organization_id.in_(organization_ids),
                VideoSubmission.status == SubmissionStatus.APPROVED.value,
            )
        ).all()
    )
    latest_views, tracked_videos, views_freshness = _latest_approved_views(
        db, submission_ids=approved_ids
    )
    avg_views = (
        round(latest_views / tracked_videos, 1)
        if latest_views is not None and tracked_videos > 0
        else None
    )
    decided_subs = len(approved_ids) + rejected_submissions
    approval_rate = (
        round((len(approved_ids) / decided_subs) * 100.0, 1) if decided_subs > 0 else None
    )

    org_row = db.scalar(select(Organization).where(Organization.id.in_(organization_ids)))
    pending_apps_rows = db.execute(
        select(CampaignApplication, Campaign.title)
        .join(Campaign, Campaign.id == CampaignApplication.campaign_id)
        .where(
            CampaignApplication.organization_id.in_(organization_ids),
            CampaignApplication.status == ApplicationStatus.PENDING.value,
        )
        .order_by(CampaignApplication.applied_at.asc())
        .limit(5)
    ).all()
    pending_subs_rows = db.execute(
        select(VideoSubmission, Campaign.title)
        .join(Campaign, Campaign.id == VideoSubmission.campaign_id)
        .where(
            VideoSubmission.organization_id.in_(organization_ids),
            VideoSubmission.status.in_(
                (SubmissionStatus.SUBMITTED.value, SubmissionStatus.UNDER_REVIEW.value)
            ),
        )
        .order_by(VideoSubmission.submitted_at.asc())
        .limit(5)
    ).all()
    org_campaigns = db.scalars(
        select(Campaign)
        .where(Campaign.organization_id.in_(organization_ids))
        .order_by(Campaign.updated_at.desc())
        .limit(8)
    ).all()
    campaign_overview: list[dict] = []
    for c in org_campaigns:
        c_apps = (
            db.scalar(
                select(func.count())
                .select_from(CampaignApplication)
                .where(CampaignApplication.campaign_id == c.id)
            )
            or 0
        )
        c_accepted = (
            db.scalar(
                select(func.count())
                .select_from(CampaignMember)
                .where(CampaignMember.campaign_id == c.id)
            )
            or 0
        )
        c_approved_ids = list(
            db.scalars(
                select(VideoSubmission.id).where(
                    VideoSubmission.campaign_id == c.id,
                    VideoSubmission.status == SubmissionStatus.APPROVED.value,
                )
            ).all()
        )
        c_views, _, _ = _latest_approved_views(db, submission_ids=c_approved_ids)
        campaign_overview.append(
            {
                "id": str(c.id),
                "title": c.title,
                "platform": c.platform,
                "status": c.status,
                "applications": c_apps,
                "accepted_creators": c_accepted,
                "max_creator_slots": c.max_creator_slots,
                "approved_submissions": len(c_approved_ids),
                "current_views": c_views,
            }
        )

    gold_rows, data_mode, is_demo_data = _resolve_agency_gold(
        db, organization_ids=organization_ids
    )
    gold_org = gold_rows[0] if gold_rows else None
    gold_source = "Demo sandbox Gold summary (demo_only)" if is_demo_data else "Gold analytics summary"
    auth_rows = _serialize_authenticity_rows(
        db,
        data_mode=data_mode,
        organization_ids=None if is_demo_data else organization_ids,
    )
    trend_sub_ids = [
        UUID(r["submission_id"]) for r in auth_rows
    ]
    monthly_trend = _compute_monthly_views_trend(
        db, data_mode=data_mode, submission_ids=trend_sub_ids
    )
    platform_breakdown = _compute_platform_breakdown(auth_rows)
    effective_views = (
        _serialize_float(gold_org.latest_views)
        if gold_org is not None and gold_org.latest_views is not None
        else latest_views
    )
    effective_freshness = (
        gold_org.snapshot_freshness_at
        if gold_org is not None and gold_org.snapshot_freshness_at is not None
        else views_freshness
    )

    return {
        "generated_at": now.isoformat(),
        "organization_scoped": True,
        "data_mode": data_mode,
        "is_demo_data": is_demo_data,
        "monthly_trend": monthly_trend,
        "platform_breakdown": platform_breakdown,
        "verification_status": org_row.verification_status if org_row else "unsubmitted",
        "authenticity_summary": (
            {
                "eligible_submissions": gold_org.eligible_submissions,
                "pending_submissions": gold_org.pending_submissions,
                "on_hold_submissions": gold_org.on_hold_submissions,
                "latest_views": _serialize_float(gold_org.latest_views),
                "latest_likes": _serialize_float(gold_org.latest_likes),
                "latest_comments": _serialize_float(gold_org.latest_comments),
                "latest_shares": _serialize_float(gold_org.latest_shares),
                "engagement_rate_pct": _serialize_float(gold_org.engagement_rate_pct),
                "currency": gold_org.currency,
                "estimated_amount": _serialize_float(gold_org.estimated_amount),
                "on_hold_amount": _serialize_float(gold_org.on_hold_amount),
                "eligible_amount": _serialize_float(gold_org.eligible_amount),
                "calculated_at": gold_org.calculated_at.isoformat(),
            }
            if gold_org is not None
            else None
        ),
        "authenticity_rows": auth_rows,
        "metrics": [
            _metric(
                key="active_campaigns",
                label="Active campaigns",
                value=active_campaigns,
                calculation="Count of campaigns in published or active status for this organization.",
                data_source="Campaign records",
                freshness=now,
            ),
            _metric(
                key="draft_campaigns",
                label="Draft campaigns",
                value=draft_campaigns,
                calculation="Count of campaigns in draft status for this organization.",
                data_source="Campaign records",
                freshness=now,
            ),
            _metric(
                key="total_applications",
                label="Total applications",
                value=total_apps,
                calculation="Count of all applications submitted to this organization's campaigns.",
                data_source="Application records",
                freshness=now,
            ),
            _metric(
                key="pending_applications",
                label="Pending applications",
                value=pending_apps,
                calculation="Count of applications currently awaiting review decision.",
                data_source="Application records",
                freshness=now,
            ),
            _metric(
                key="accepted_creators",
                label="Accepted creators",
                value=accepted_creators,
                calculation="Count of accepted campaign participations.",
                data_source="Participation records",
                freshness=now,
            ),
            _metric(
                key="total_submissions",
                label="Total submissions",
                value=total_submissions,
                calculation="Count of all video submissions received across this organization's campaigns.",
                data_source="Submission records",
                freshness=now,
            ),
            _metric(
                key="submissions_awaiting_review",
                label="Submissions awaiting review",
                value=awaiting_review,
                calculation="Count of submissions in submitted or under_review status.",
                data_source="Submission records",
                freshness=now,
            ),
            _metric(
                key="approved_submissions",
                label="Approved submissions",
                value=len(approved_ids),
                calculation="Count of submissions with status approved.",
                data_source="Submission records",
                freshness=now,
            ),
            _metric(
                key="approved_video_views",
                label="Total current views",
                value=effective_views,
                calculation="Sum of latest valid views snapshot per submission from Gold analytics.",
                data_source=gold_source if gold_org is not None else "Verified API snapshots",
                freshness=effective_freshness or now,
                unavailable_reason=None
                if effective_views is not None
                else "No verified social API metric snapshots recorded yet.",
            ),
            _metric(
                key="avg_views_per_video",
                label="Avg views per video",
                value=avg_views,
                calculation="Total current views divided by approved videos with verified snapshots.",
                data_source="Verified API snapshots",
                freshness=views_freshness or now,
                unavailable_reason=None
                if avg_views is not None
                else "Requires at least one approved video with verified view snapshots.",
            ),
            _metric(
                key="submission_approval_rate_pct",
                label="Approval rate (%)",
                value=approval_rate,
                calculation="(approved / (approved + rejected)) * 100 for reviewed submissions.",
                data_source="Submission records",
                freshness=now,
                unavailable_reason=None
                if approval_rate is not None
                else "No approved or rejected submissions recorded yet.",
            ),
        ],
        "pending_applications_queue": [
            {
                "id": str(a.id),
                "campaign_title": title,
                "applied_at": a.applied_at.isoformat(),
            }
            for a, title in pending_apps_rows
        ],
        "pending_submissions_queue": [
            {
                "id": str(s.id),
                "campaign_title": title,
                "platform": s.platform,
                "current_version_number": s.current_version_number,
                "status": s.status,
                "submitted_at": s.submitted_at.isoformat(),
            }
            for s, title in pending_subs_rows
        ],
        "campaign_overview": campaign_overview,
    }


def get_creator_dashboard(db: Session, *, creator_user_id: UUID) -> dict:
    now = datetime.now(UTC)
    total_apps = (
        db.scalar(
            select(func.count())
            .select_from(CampaignApplication)
            .where(CampaignApplication.creator_user_id == creator_user_id)
        )
        or 0
    )
    pending_apps = (
        db.scalar(
            select(func.count())
            .select_from(CampaignApplication)
            .where(
                CampaignApplication.creator_user_id == creator_user_id,
                CampaignApplication.status == ApplicationStatus.PENDING.value,
            )
        )
        or 0
    )
    accepted_campaigns = (
        db.scalar(
            select(func.count())
            .select_from(CampaignMember)
            .where(CampaignMember.creator_user_id == creator_user_id)
        )
        or 0
    )
    active_participation = (
        db.scalar(
            select(func.count())
            .select_from(CampaignMember)
            .where(
                CampaignMember.creator_user_id == creator_user_id,
                CampaignMember.status == CampaignMemberStatus.ACTIVE.value,
            )
        )
        or 0
    )
    awaiting_review = (
        db.scalar(
            select(func.count())
            .select_from(VideoSubmission)
            .where(
                VideoSubmission.creator_user_id == creator_user_id,
                VideoSubmission.status.in_(
                    (SubmissionStatus.SUBMITTED.value, SubmissionStatus.UNDER_REVIEW.value)
                ),
            )
        )
        or 0
    )
    revision_requests = (
        db.scalar(
            select(func.count())
            .select_from(VideoSubmission)
            .where(
                VideoSubmission.creator_user_id == creator_user_id,
                VideoSubmission.status == SubmissionStatus.CHANGES_REQUESTED.value,
            )
        )
        or 0
    )
    rejected_apps = (
        db.scalar(
            select(func.count())
            .select_from(CampaignApplication)
            .where(
                CampaignApplication.creator_user_id == creator_user_id,
                CampaignApplication.status == ApplicationStatus.REJECTED.value,
            )
        )
        or 0
    )
    total_submissions = (
        db.scalar(
            select(func.count())
            .select_from(VideoSubmission)
            .where(VideoSubmission.creator_user_id == creator_user_id)
        )
        or 0
    )
    approved_ids = list(
        db.scalars(
            select(VideoSubmission.id).where(
                VideoSubmission.creator_user_id == creator_user_id,
                VideoSubmission.status == SubmissionStatus.APPROVED.value,
            )
        ).all()
    )
    latest_views, _, views_freshness = _latest_approved_views(db, submission_ids=approved_ids)

    decided_apps = accepted_campaigns + rejected_apps
    acceptance_rate = (
        round((accepted_campaigns / decided_apps) * 100.0, 1) if decided_apps > 0 else None
    )

    revision_rows = db.execute(
        select(VideoSubmission, Campaign.title)
        .join(Campaign, Campaign.id == VideoSubmission.campaign_id)
        .where(
            VideoSubmission.creator_user_id == creator_user_id,
            VideoSubmission.status == SubmissionStatus.CHANGES_REQUESTED.value,
        )
        .order_by(VideoSubmission.updated_at.desc())
        .limit(5)
    ).all()
    recent_sub_rows = db.execute(
        select(VideoSubmission, Campaign.title)
        .join(Campaign, Campaign.id == VideoSubmission.campaign_id)
        .where(VideoSubmission.creator_user_id == creator_user_id)
        .order_by(VideoSubmission.updated_at.desc())
        .limit(5)
    ).all()

    gold_creator, data_mode, is_demo_data = _resolve_creator_gold(
        db, creator_user_id=creator_user_id
    )
    gold_source = "Demo sandbox Gold summary (demo_only)" if is_demo_data else "Gold analytics summary"
    auth_rows = _serialize_authenticity_rows(
        db,
        data_mode=data_mode,
        creator_user_id=None if is_demo_data else creator_user_id,
    )
    monthly_trend = _compute_monthly_views_trend(
        db,
        data_mode=data_mode,
        submission_ids=[UUID(r["submission_id"]) for r in auth_rows],
    )
    platform_breakdown = _compute_platform_breakdown(auth_rows)
    effective_views = (
        _serialize_float(gold_creator.latest_views)
        if gold_creator is not None and gold_creator.latest_views is not None
        else latest_views
    )
    effective_eligible = (
        _serialize_float(gold_creator.eligible_amount) if gold_creator is not None else None
    )
    effective_freshness = (
        gold_creator.snapshot_freshness_at
        if gold_creator is not None and gold_creator.snapshot_freshness_at is not None
        else views_freshness
    )

    return {
        "generated_at": now.isoformat(),
        "data_mode": data_mode,
        "is_demo_data": is_demo_data,
        "monthly_trend": monthly_trend,
        "platform_breakdown": platform_breakdown,
        "payments_notice": (
            "SLASH does not process payments or escrow in version 1. "
            "Amounts become eligible only after all 5 authenticity checks pass."
        ),
        "authenticity_summary": (
            {
                "eligible_submissions": gold_creator.eligible_submissions,
                "pending_submissions": gold_creator.pending_submissions,
                "on_hold_submissions": gold_creator.on_hold_submissions,
                "latest_views": _serialize_float(gold_creator.latest_views),
                "latest_likes": _serialize_float(gold_creator.latest_likes),
                "latest_comments": _serialize_float(gold_creator.latest_comments),
                "latest_shares": _serialize_float(gold_creator.latest_shares),
                "currency": gold_creator.currency,
                "estimated_amount": _serialize_float(gold_creator.estimated_amount),
                "on_hold_amount": _serialize_float(gold_creator.on_hold_amount),
                "eligible_amount": _serialize_float(gold_creator.eligible_amount),
                "calculated_at": gold_creator.calculated_at.isoformat(),
            }
            if gold_creator is not None
            else None
        ),
        "authenticity_rows": auth_rows,
        "metrics": [
            _metric(
                key="approved_video_views",
                label="Total current views",
                value=effective_views,
                calculation="Sum of latest valid views snapshot per submission from Gold analytics.",
                data_source=gold_source if gold_creator is not None else "Verified API snapshots",
                freshness=effective_freshness or now,
                unavailable_reason=None
                if effective_views is not None
                else "No authorized social API metrics available yet.",
            ),
            _metric(
                key="estimated_view_earnings",
                label="Eligible balance (verified)",
                value=effective_eligible,
                calculation="Sum of campaign payouts for submissions passing ALL 5 authenticity checks.",
                data_source=gold_source if gold_creator is not None else "Campaign terms and API snapshots",
                freshness=effective_freshness or now,
                unavailable_reason=None
                if effective_eligible is not None
                else (
                    "Requires all 5 authenticity checks to pass (approved, verified owner, "
                    "trusted metrics, clean account, anomaly clear). Payments occur outside SLASH v1."
                ),
            ),
            _metric(
                key="total_submissions",
                label="Total submissions",
                value=total_submissions,
                calculation="Count of all video URL submissions created by this creator.",
                data_source="Submission records",
                freshness=now,
            ),
            _metric(
                key="approved_submissions",
                label="Approved submissions",
                value=len(approved_ids),
                calculation="Count of approved video submissions by this creator.",
                data_source="Submission records",
                freshness=now,
            ),
            _metric(
                key="active_participation",
                label="Active campaigns",
                value=active_participation,
                calculation="Count of active campaign participations.",
                data_source="Participation records",
                freshness=now,
            ),
            _metric(
                key="revision_requests",
                label="Revision requests",
                value=revision_requests,
                calculation="Count of submissions requiring updated video URL resubmission.",
                data_source="Submission records",
                freshness=now,
            ),
            _metric(
                key="submissions_awaiting_review",
                label="Submissions awaiting review",
                value=awaiting_review,
                calculation="Count of submissions in submitted or under_review status.",
                data_source="Submission records",
                freshness=now,
            ),
            _metric(
                key="applications_submitted",
                label="Applications submitted",
                value=total_apps,
                calculation="Count of all campaign applications submitted by this creator.",
                data_source="Application records",
                freshness=now,
            ),
            _metric(
                key="pending_applications",
                label="Pending applications",
                value=pending_apps,
                calculation="Count of applications currently pending agency decision.",
                data_source="Application records",
                freshness=now,
            ),
            _metric(
                key="accepted_campaigns",
                label="Accepted campaigns",
                value=accepted_campaigns,
                calculation="Count of accepted campaign participations.",
                data_source="Participation records",
                freshness=now,
            ),
            _metric(
                key="acceptance_rate_pct",
                label="Acceptance rate (%)",
                value=acceptance_rate,
                calculation="(accepted / (accepted + rejected)) * 100 for decided applications.",
                data_source="Application records",
                freshness=now,
                unavailable_reason=None
                if acceptance_rate is not None
                else "No accepted or rejected applications recorded yet.",
            ),
        ],
        "action_required_revisions": [
            {
                "id": str(s.id),
                "campaign_title": title,
                "platform": s.platform,
                "current_version_number": s.current_version_number,
                "updated_at": s.updated_at.isoformat(),
            }
            for s, title in revision_rows
        ],
        "recent_submissions": [
            {
                "id": str(s.id),
                "campaign_title": title,
                "platform": s.platform,
                "current_version_number": s.current_version_number,
                "status": s.status,
                "updated_at": s.updated_at.isoformat(),
            }
            for s, title in recent_sub_rows
        ],
    }


def get_admin_dashboard(db: Session) -> dict:
    settings = get_settings()
    now = datetime.now(UTC)
    pending_agencies = (
        db.scalar(
            select(func.count())
            .select_from(Organization)
            .where(Organization.verification_status == AgencyVerificationStatus.PENDING.value)
        )
        or 0
    )
    active_users = (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.status == UserStatus.ACTIVE.value)
        )
        or 0
    )
    disabled_users = (
        db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.status == UserStatus.DISABLED.value)
        )
        or 0
    )
    open_reports = (
        db.scalar(
            select(func.count())
            .select_from(AbuseReport)
            .where(AbuseReport.status == AbuseReportStatus.OPEN.value)
        )
        or 0
    )
    pending_outbox = (
        db.scalar(
            select(func.count())
            .select_from(OutboxEvent)
            .where(OutboxEvent.status == OutboxStatus.PENDING.value)
        )
        or 0
    )
    failed_outbox = (
        db.scalar(
            select(func.count())
            .select_from(OutboxEvent)
            .where(OutboxEvent.status == OutboxStatus.FAILED.value)
        )
        or 0
    )
    gold_platform, data_mode, is_demo_data = _resolve_admin_gold(db)
    auth_rows = _serialize_authenticity_rows(db, data_mode=data_mode)
    monthly_trend = _compute_monthly_views_trend(
        db,
        data_mode=data_mode,
        submission_ids=[UUID(r["submission_id"]) for r in auth_rows],
    )
    platform_breakdown = _compute_platform_breakdown(auth_rows)
    return {
        "generated_at": now.isoformat(),
        "data_mode": data_mode,
        "is_demo_data": is_demo_data,
        "monthly_trend": monthly_trend,
        "platform_breakdown": platform_breakdown,
        "authenticity_summary": (
            {
                "tracked_campaigns": gold_platform.tracked_campaigns,
                "tracked_submissions": gold_platform.tracked_submissions,
                "eligible_submissions": gold_platform.eligible_submissions,
                "pending_submissions": gold_platform.pending_submissions,
                "on_hold_submissions": gold_platform.on_hold_submissions,
                "latest_views": _serialize_float(gold_platform.latest_views),
                "latest_likes": _serialize_float(gold_platform.latest_likes),
                "latest_comments": _serialize_float(gold_platform.latest_comments),
                "latest_shares": _serialize_float(gold_platform.latest_shares),
                "currency": gold_platform.currency,
                "estimated_amount": _serialize_float(gold_platform.estimated_amount),
                "on_hold_amount": _serialize_float(gold_platform.on_hold_amount),
                "eligible_amount": _serialize_float(gold_platform.eligible_amount),
                "calculated_at": gold_platform.calculated_at.isoformat(),
            }
            if gold_platform is not None
            else None
        ),
        "authenticity_rows": auth_rows,
        "metrics": [
            _metric(
                key="agency_verification_queue",
                label="Agencies pending verification",
                value=pending_agencies,
                calculation="Count of organizations with verification_status = pending.",
                data_source="postgresql.organizations",
                freshness=now,
            ),
            _metric(
                key="active_users",
                label="Active accounts",
                value=active_users,
                calculation="Count of users with status = active.",
                data_source="postgresql.users",
                freshness=now,
            ),
            _metric(
                key="disabled_users",
                label="Disabled accounts",
                value=disabled_users,
                calculation="Count of users with status = disabled.",
                data_source="postgresql.users",
                freshness=now,
            ),
            _metric(
                key="open_abuse_reports",
                label="Open abuse reports",
                value=open_reports,
                calculation="Count of abuse_reports with status = open.",
                data_source="postgresql.abuse_reports",
                freshness=now,
            ),
            _metric(
                key="pending_outbox_events",
                label="Pending outbox events",
                value=pending_outbox,
                calculation="Count of outbox_events awaiting delivery to analytics.",
                data_source="postgresql.outbox_events",
                freshness=now,
            ),
            _metric(
                key="failed_outbox_events",
                label="Failed outbox events",
                value=failed_outbox,
                calculation="Count of outbox_events with status = failed.",
                data_source="postgresql.outbox_events",
                freshness=now,
            ),
        ],
        "integrations": {
            "email": settings.email_provider,
            "youtube": "enabled" if settings.youtube_integration_enabled else "unconfigured",
            "tiktok": "enabled" if settings.tiktok_integration_enabled else "unconfigured",
            "instagram": "enabled" if settings.instagram_integration_enabled else "unconfigured",
            "fabric_export": "enabled" if settings.fabric_export_enabled else "disabled",
        },
    }
