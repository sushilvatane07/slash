"""Deterministic 5-check authenticity gate & Gold summary recomputation.

Strict guarantees:
- Demo (`data_mode="demo"`, `verification_status="demo_only"`) and production
  (`data_mode="prod"`, `api_verified` / `admin_verified`) lanes are strictly isolated.
- Latest valid snapshot ONLY per submission/metric (never sums historical snapshots).
- Missing metrics stay `None` (never coerced to 0).
- `eligible_amount` is populated ONLY when ALL 5 deterministic checks pass.
"""

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.analytics import (
    GoldAgencyPerformanceSummary,
    GoldCreatorEarningsSummary,
    GoldPlatformOverviewSummary,
    GoldSubmissionAuthenticity,
    VideoMetricSnapshot,
)
from app.models.campaigns import Campaign, CampaignMember
from app.models.enums import (
    AbuseReportStatus,
    AgencyVerificationStatus,
    AnalyticsDataMode,
    AuthenticityStatus,
    CampaignMemberStatus,
    CampaignStatus,
    CompensationType,
    MetricVerificationStatus,
    SubmissionStatus,
    UserStatus,
)
from app.models.identity import Organization, OrganizationCreatorBan, SocialAccount, User
from app.models.platform import AbuseReport
from app.models.submissions import SubmissionVersion, VideoSubmission

STALE_SNAPSHOT_DAYS = 14
SPIKE_GROWTH_THRESHOLD_PCT = Decimal(500)
HIGH_VIEWS_ZERO_ENGAGEMENT_THRESHOLD = Decimal(10000)
DEMO_EMAIL_SUFFIX = "@demo.slash.local"
DEMO_SLUG_PREFIX = "demo-"


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _is_demo_record(*, campaign_slug: str, creator_email: str) -> bool:
    return campaign_slug.startswith(DEMO_SLUG_PREFIX) or creator_email.lower().endswith(
        DEMO_EMAIL_SUFFIX
    )


def _sum_optional_decimals(values: list[Decimal | None]) -> Decimal | None:
    present = [v for v in values if v is not None]
    if not present:
        return None
    return sum(present, start=Decimal(0))


def _compute_growth_pct(latest: Decimal | None, previous: Decimal | None) -> Decimal | None:
    if latest is None or previous is None or previous == 0:
        return None
    return (((latest - previous) / previous) * Decimal(100)).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )


def _compute_engagement_rate_pct(
    views: Decimal | None,
    likes: Decimal | None,
    comments: Decimal | None,
    shares: Decimal | None,
) -> Decimal | None:
    if views is None or views <= 0:
        return None
    engagement = (likes or Decimal(0)) + (comments or Decimal(0)) + (shares or Decimal(0))
    if likes is None and comments is None and shares is None:
        return None
    return ((engagement / views) * Decimal(100)).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )


def _compute_gross_estimated_amount(
    *,
    compensation_type: str,
    compensation_amount: Decimal | None,
    latest_views: Decimal | None,
) -> Decimal | None:
    if compensation_amount is None:
        return None
    if compensation_type == CompensationType.FIXED.value:
        return Decimal(str(compensation_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if compensation_type == CompensationType.PERFORMANCE_BASED.value:
        if latest_views is None:
            return None
        return (
            (latest_views / Decimal(1000)) * Decimal(str(compensation_amount))
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return None


def _allowed_statuses_for_mode(data_mode: str) -> tuple[str, ...]:
    if data_mode == AnalyticsDataMode.DEMO.value:
        return (MetricVerificationStatus.DEMO_ONLY.value,)
    return (
        MetricVerificationStatus.API_VERIFIED.value,
        MetricVerificationStatus.ADMIN_VERIFIED.value,
    )


def recompute_gold_summaries(
    db: Session,
    *,
    data_mode: str = AnalyticsDataMode.PROD.value,
    as_of: datetime | None = None,
) -> dict[str, int]:
    """Recompute all 4 Gold serving tables strictly for the requested data_mode."""
    if data_mode not in (AnalyticsDataMode.PROD.value, AnalyticsDataMode.DEMO.value):
        raise ValueError(f"Unsupported data_mode: {data_mode}")

    now = _as_utc(as_of) or datetime.now(UTC)
    allowed_statuses = _allowed_statuses_for_mode(data_mode)

    # Clear existing rows strictly for this mode only (never touches the other mode).
    db.execute(
        delete(GoldSubmissionAuthenticity).where(
            GoldSubmissionAuthenticity.data_mode == data_mode
        )
    )
    db.execute(
        delete(GoldCreatorEarningsSummary).where(
            GoldCreatorEarningsSummary.data_mode == data_mode
        )
    )
    db.execute(
        delete(GoldAgencyPerformanceSummary).where(
            GoldAgencyPerformanceSummary.data_mode == data_mode
        )
    )
    db.execute(
        delete(GoldPlatformOverviewSummary).where(
            GoldPlatformOverviewSummary.data_mode == data_mode
        )
    )

    # Load submissions joined with campaign, org, and creator user.
    rows = db.execute(
        select(VideoSubmission, Campaign, Organization, User)
        .join(Campaign, Campaign.id == VideoSubmission.campaign_id)
        .join(Organization, Organization.id == VideoSubmission.organization_id)
        .join(User, User.id == VideoSubmission.creator_user_id)
    ).all()

    scoped_rows = [
        (sub, camp, org, user)
        for sub, camp, org, user in rows
        if _is_demo_record(campaign_slug=camp.slug, creator_email=user.email)
        == (data_mode == AnalyticsDataMode.DEMO.value)
    ]

    if not scoped_rows:
        db.commit()
        return {
            "submissions": 0,
            "creators": 0,
            "agencies": 0,
            "platform_rows": 0,
        }

    sub_ids = [sub.id for sub, _, _, _ in scoped_rows]
    campaign_ids = {camp.id for _, camp, _, _ in scoped_rows}
    org_ids = {org.id for _, _, org, _ in scoped_rows}
    creator_ids = {user.id for _, _, _, user in scoped_rows}

    # Preload supporting verification & integrity tables.
    members = db.scalars(
        select(CampaignMember).where(
            CampaignMember.campaign_id.in_(campaign_ids),
            CampaignMember.creator_user_id.in_(creator_ids),
        )
    ).all()
    member_status_map: dict[tuple[UUID, UUID], str] = {
        (m.campaign_id, m.creator_user_id): m.status for m in members
    }

    bans = db.scalars(
        select(OrganizationCreatorBan).where(
            OrganizationCreatorBan.organization_id.in_(org_ids),
            OrganizationCreatorBan.creator_user_id.in_(creator_ids),
        )
    ).all()
    banned_pairs: set[tuple[UUID, UUID]] = {(b.organization_id, b.creator_user_id) for b in bans}

    verified_social_pairs: set[tuple[UUID, str]] = {
        (acc.creator_user_id, acc.platform)
        for acc in db.scalars(
            select(SocialAccount).where(
                SocialAccount.creator_user_id.in_(creator_ids),
                SocialAccount.bio_verification_status == "verified",
            )
        ).all()
    }

    # Latest normalized URL per non-rejected submission (to detect duplicate URLs across submissions).
    version_rows = db.scalars(
        select(SubmissionVersion)
        .where(SubmissionVersion.submission_id.in_(sub_ids))
        .order_by(SubmissionVersion.version_number.desc())
    ).all()
    latest_url_by_sub: dict[UUID, str] = {}
    for ver in version_rows:
        if ver.submission_id not in latest_url_by_sub and ver.normalized_url:
            latest_url_by_sub[ver.submission_id] = ver.normalized_url.strip().lower()

    url_owners: dict[str, set[UUID]] = defaultdict(set)
    for sub, _, _, _ in scoped_rows:
        if sub.status == SubmissionStatus.REJECTED.value:
            continue
        url = latest_url_by_sub.get(sub.id)
        if url:
            url_owners[url].add(sub.id)

    # Open or under-review abuse reports.
    open_reports = db.scalars(
        select(AbuseReport).where(
            AbuseReport.status.in_(
                (AbuseReportStatus.OPEN.value, AbuseReportStatus.UNDER_REVIEW.value)
            )
        )
    ).all()
    reported_targets: set[tuple[str, str]] = {
        (r.target_type.lower(), str(r.target_id).lower()) for r in open_reports
    }

    # Metric snapshots strictly filtered by data_mode's allowed verification statuses.
    snap_rows = db.scalars(
        select(VideoMetricSnapshot)
        .where(
            VideoMetricSnapshot.submission_id.in_(sub_ids),
            VideoMetricSnapshot.verification_status.in_(allowed_statuses),
        )
        .order_by(VideoMetricSnapshot.captured_at.desc())
    ).all()
    snaps_by_sub_metric: dict[tuple[UUID, str], list[VideoMetricSnapshot]] = defaultdict(list)
    for snap in snap_rows:
        snaps_by_sub_metric[(snap.submission_id, snap.metric_name)].append(snap)

    auth_records: list[GoldSubmissionAuthenticity] = []
    by_creator: dict[UUID, list[GoldSubmissionAuthenticity]] = defaultdict(list)
    by_org: dict[UUID, list[GoldSubmissionAuthenticity]] = defaultdict(list)
    org_campaign_sets: dict[UUID, set[UUID]] = defaultdict(set)

    for sub, camp, org, user in scoped_rows:
        org_campaign_sets[org.id].add(camp.id)

        def _latest_and_prev(
            metric_name: str,
            _sid: UUID = sub.id,
        ) -> tuple[Decimal | None, Decimal | None, VideoMetricSnapshot | None]:
            seq = [s for s in snaps_by_sub_metric.get((_sid, metric_name), []) if s.metric_value is not None]
            if not seq:
                return None, None, None
            latest_s = seq[0]
            prev_s = seq[1] if len(seq) > 1 else None
            return (
                Decimal(str(latest_s.metric_value)),
                Decimal(str(prev_s.metric_value)) if prev_s is not None else None,
                latest_s,
            )

        latest_views, prev_views, latest_views_snap = _latest_and_prev("views")
        latest_likes, prev_likes, latest_likes_snap = _latest_and_prev("likes")
        latest_comments, prev_comments, latest_comments_snap = _latest_and_prev("comments")
        latest_shares, _prev_shares, latest_shares_snap = _latest_and_prev("shares")

        freshness_candidates = [
            _as_utc(s.captured_at)
            for s in (latest_views_snap, latest_likes_snap, latest_comments_snap, latest_shares_snap)
            if s is not None
        ]
        snapshot_freshness_at = max(freshness_candidates) if freshness_candidates else None

        views_growth_pct = _compute_growth_pct(latest_views, prev_views)
        engagement_rate_pct = _compute_engagement_rate_pct(
            latest_views, latest_likes, latest_comments, latest_shares
        )

        # ---- 5 DETERMINISTIC AUTHENTICITY CHECKS ----
        hold_reasons: list[str] = []

        # 1. Submission approved by agency
        check_submission_approved = sub.status == SubmissionStatus.APPROVED.value

        # 2. Creator ownership verified (bio verified account + matched video owner)
        check_ownership_verified = (
            sub.ownership_status == "verified_owner"
            and (user.id, sub.platform) in verified_social_pairs
        )

        # 3. Trusted metric source for this lane
        check_trusted_metric_source = (
            latest_views_snap is not None
            and latest_views is not None
            and latest_views_snap.verification_status in allowed_statuses
        )

        # 4. Account & campaign clean (no ban, not removed, active org/campaign, no duplicate URL)
        check_account_and_campaign_clean = True
        if user.status != UserStatus.ACTIVE.value:
            check_account_and_campaign_clean = False
            hold_reasons.append("creator_account_not_active")
        if (org.id, user.id) in banned_pairs:
            check_account_and_campaign_clean = False
            hold_reasons.append("creator_banned_by_agency")
        if member_status_map.get((camp.id, user.id)) == CampaignMemberStatus.REMOVED.value:
            check_account_and_campaign_clean = False
            hold_reasons.append("creator_removed_from_campaign")
        if camp.status in (CampaignStatus.PAUSED.value, CampaignStatus.ARCHIVED.value):
            check_account_and_campaign_clean = False
            hold_reasons.append("campaign_paused_or_archived")
        if org.verification_status in (
            AgencyVerificationStatus.SUSPENDED.value,
            AgencyVerificationStatus.REJECTED.value,
        ):
            check_account_and_campaign_clean = False
            hold_reasons.append("agency_suspended_or_rejected")
        norm_url = latest_url_by_sub.get(sub.id)
        if norm_url and len(url_owners.get(norm_url, set())) > 1:
            check_account_and_campaign_clean = False
            hold_reasons.append("duplicate_video_url")

        # 5. Anomaly & integrity clear (abuse reports, snapshot freshness, spike/flat engagement)
        check_anomaly_clear = True
        sub_id_str = str(sub.id).lower()
        user_id_str = str(user.id).lower()
        camp_id_str = str(camp.id).lower()
        if (
            ("submission", sub_id_str) in reported_targets
            or ("video_submission", sub_id_str) in reported_targets
            or ("user", user_id_str) in reported_targets
            or ("creator", user_id_str) in reported_targets
            or ("campaign", camp_id_str) in reported_targets
        ):
            check_anomaly_clear = False
            hold_reasons.append("open_abuse_report")

        if latest_views_snap is not None:
            latest_ts = _as_utc(latest_views_snap.captured_at)
            if latest_ts is not None and (now - latest_ts) > timedelta(days=STALE_SNAPSHOT_DAYS):
                check_anomaly_clear = False
                hold_reasons.append("stale_metric_snapshot")

        if (
            views_growth_pct is not None
            and views_growth_pct > SPIKE_GROWTH_THRESHOLD_PCT
            and (
                (prev_likes is not None and latest_likes is not None and latest_likes == prev_likes)
                and (
                    prev_comments is not None
                    and latest_comments is not None
                    and latest_comments == prev_comments
                )
            )
        ):
            check_anomaly_clear = False
            hold_reasons.append("suspicious_view_spike_flat_engagement")

        if (
            latest_views is not None
            and latest_views >= HIGH_VIEWS_ZERO_ENGAGEMENT_THRESHOLD
            and (latest_likes is None or latest_likes == 0)
            and (latest_comments is None or latest_comments == 0)
        ):
            check_anomaly_clear = False
            hold_reasons.append("high_views_zero_engagement")

        # Final authenticity status classification
        if not check_account_and_campaign_clean or not check_anomaly_clear:
            auth_status = AuthenticityStatus.ON_HOLD.value
        elif (
            check_submission_approved
            and check_ownership_verified
            and check_trusted_metric_source
            and check_account_and_campaign_clean
            and check_anomaly_clear
        ):
            auth_status = AuthenticityStatus.ELIGIBLE.value
        else:
            auth_status = AuthenticityStatus.PENDING_VERIFICATION.value

        gross_estimated = _compute_gross_estimated_amount(
            compensation_type=camp.compensation_type,
            compensation_amount=Decimal(str(camp.compensation_amount))
            if camp.compensation_amount is not None
            else None,
            latest_views=latest_views,
        )
        eligible_amount = (
            gross_estimated if auth_status == AuthenticityStatus.ELIGIBLE.value else None
        )

        rec = GoldSubmissionAuthenticity(
            submission_id=sub.id,
            data_mode=data_mode,
            campaign_id=camp.id,
            organization_id=org.id,
            creator_user_id=user.id,
            platform=sub.platform,
            latest_views=latest_views,
            latest_likes=latest_likes,
            latest_comments=latest_comments,
            latest_shares=latest_shares,
            engagement_rate_pct=engagement_rate_pct,
            views_growth_pct=views_growth_pct,
            check_submission_approved=check_submission_approved,
            check_ownership_verified=check_ownership_verified,
            check_trusted_metric_source=check_trusted_metric_source,
            check_account_and_campaign_clean=check_account_and_campaign_clean,
            check_anomaly_clear=check_anomaly_clear,
            authenticity_status=auth_status,
            hold_reasons=hold_reasons,
            currency=camp.currency or "USD",
            gross_estimated_amount=gross_estimated,
            eligible_amount=eligible_amount,
            verification_source=(
                latest_views_snap.verification_status
                if latest_views_snap is not None
                else "unavailable"
            ),
            snapshot_freshness_at=snapshot_freshness_at,
            calculated_at=now,
        )
        db.add(rec)
        auth_records.append(rec)
        by_creator[user.id].append(rec)
        by_org[org.id].append(rec)

    # Creator summaries
    for creator_id, recs in by_creator.items():
        fresh_list = [r.snapshot_freshness_at for r in recs if r.snapshot_freshness_at is not None]
        db.add(
            GoldCreatorEarningsSummary(
                creator_user_id=creator_id,
                data_mode=data_mode,
                total_submissions=len(recs),
                approved_submissions=sum(1 for r in recs if r.check_submission_approved),
                eligible_submissions=sum(
                    1 for r in recs if r.authenticity_status == AuthenticityStatus.ELIGIBLE.value
                ),
                pending_submissions=sum(
                    1
                    for r in recs
                    if r.authenticity_status == AuthenticityStatus.PENDING_VERIFICATION.value
                ),
                on_hold_submissions=sum(
                    1 for r in recs if r.authenticity_status == AuthenticityStatus.ON_HOLD.value
                ),
                latest_views=_sum_optional_decimals([r.latest_views for r in recs]),
                latest_likes=_sum_optional_decimals([r.latest_likes for r in recs]),
                latest_comments=_sum_optional_decimals([r.latest_comments for r in recs]),
                latest_shares=_sum_optional_decimals([r.latest_shares for r in recs]),
                currency=recs[0].currency,
                estimated_amount=_sum_optional_decimals([r.gross_estimated_amount for r in recs]),
                on_hold_amount=_sum_optional_decimals(
                    [
                        r.gross_estimated_amount
                        for r in recs
                        if r.authenticity_status == AuthenticityStatus.ON_HOLD.value
                    ]
                ),
                eligible_amount=_sum_optional_decimals([r.eligible_amount for r in recs]),
                snapshot_freshness_at=max(fresh_list) if fresh_list else None,
                calculated_at=now,
            )
        )

    # Agency summaries
    for org_id, recs in by_org.items():
        fresh_list = [r.snapshot_freshness_at for r in recs if r.snapshot_freshness_at is not None]
        total_v = _sum_optional_decimals([r.latest_views for r in recs])
        total_l = _sum_optional_decimals([r.latest_likes for r in recs])
        total_c = _sum_optional_decimals([r.latest_comments for r in recs])
        total_s = _sum_optional_decimals([r.latest_shares for r in recs])
        db.add(
            GoldAgencyPerformanceSummary(
                organization_id=org_id,
                data_mode=data_mode,
                total_campaigns=len(org_campaign_sets[org_id]),
                total_submissions=len(recs),
                approved_submissions=sum(1 for r in recs if r.check_submission_approved),
                eligible_submissions=sum(
                    1 for r in recs if r.authenticity_status == AuthenticityStatus.ELIGIBLE.value
                ),
                pending_submissions=sum(
                    1
                    for r in recs
                    if r.authenticity_status == AuthenticityStatus.PENDING_VERIFICATION.value
                ),
                on_hold_submissions=sum(
                    1 for r in recs if r.authenticity_status == AuthenticityStatus.ON_HOLD.value
                ),
                latest_views=total_v,
                latest_likes=total_l,
                latest_comments=total_c,
                latest_shares=total_s,
                engagement_rate_pct=_compute_engagement_rate_pct(total_v, total_l, total_c, total_s),
                currency=recs[0].currency,
                estimated_amount=_sum_optional_decimals([r.gross_estimated_amount for r in recs]),
                on_hold_amount=_sum_optional_decimals(
                    [
                        r.gross_estimated_amount
                        for r in recs
                        if r.authenticity_status == AuthenticityStatus.ON_HOLD.value
                    ]
                ),
                eligible_amount=_sum_optional_decimals([r.eligible_amount for r in recs]),
                snapshot_freshness_at=max(fresh_list) if fresh_list else None,
                calculated_at=now,
            )
        )

    # Platform overview summary
    all_fresh = [r.snapshot_freshness_at for r in auth_records if r.snapshot_freshness_at is not None]
    db.add(
        GoldPlatformOverviewSummary(
            data_mode=data_mode,
            tracked_campaigns=len({r.campaign_id for r in auth_records}),
            tracked_submissions=len(auth_records),
            approved_submissions=sum(1 for r in auth_records if r.check_submission_approved),
            eligible_submissions=sum(
                1 for r in auth_records if r.authenticity_status == AuthenticityStatus.ELIGIBLE.value
            ),
            pending_submissions=sum(
                1
                for r in auth_records
                if r.authenticity_status == AuthenticityStatus.PENDING_VERIFICATION.value
            ),
            on_hold_submissions=sum(
                1 for r in auth_records if r.authenticity_status == AuthenticityStatus.ON_HOLD.value
            ),
            latest_views=_sum_optional_decimals([r.latest_views for r in auth_records]),
            latest_likes=_sum_optional_decimals([r.latest_likes for r in auth_records]),
            latest_comments=_sum_optional_decimals([r.latest_comments for r in auth_records]),
            latest_shares=_sum_optional_decimals([r.latest_shares for r in auth_records]),
            currency=auth_records[0].currency,
            estimated_amount=_sum_optional_decimals([r.gross_estimated_amount for r in auth_records]),
            on_hold_amount=_sum_optional_decimals(
                [
                    r.gross_estimated_amount
                    for r in auth_records
                    if r.authenticity_status == AuthenticityStatus.ON_HOLD.value
                ]
            ),
            eligible_amount=_sum_optional_decimals([r.eligible_amount for r in auth_records]),
            snapshot_freshness_at=max(all_fresh) if all_fresh else None,
            calculated_at=now,
        )
    )

    db.commit()
    return {
        "submissions": len(auth_records),
        "creators": len(by_creator),
        "agencies": len(by_org),
        "platform_rows": 1,
    }
