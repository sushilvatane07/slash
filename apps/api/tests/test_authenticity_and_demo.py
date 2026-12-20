"""Tests for the 5-check deterministic authenticity gate and isolated demo lane."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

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
    AuthenticityStatus,
    CampaignMemberStatus,
    CampaignPlatform,
    CampaignStatus,
    CompensationType,
    MetricVerificationStatus,
    SocialAuthStatus,
    SocialPlatform,
    SubmissionStatus,
    UserRole,
    UserStatus,
)
from app.models.identity import Organization, OrganizationCreatorBan, SocialAccount, User
from app.models.platform import AbuseReport
from app.models.submissions import SubmissionVersion, VideoSubmission
from app.services.authenticity_service import recompute_gold_summaries
from app.services.dashboard_service import (
    get_admin_dashboard,
    get_agency_dashboard,
    get_creator_dashboard,
)
from scripts.seed_demo_data import seed_demo_dataset, wipe_demo_dataset


def _make_prod_submission(
    db: Session,
    *,
    slug: str,
    email: str,
    video_url: str,
    ownership_status: str = "verified_owner",
    bio_verified: bool = True,
    sub_status: str = SubmissionStatus.APPROVED.value,
    org_status: str = AgencyVerificationStatus.VERIFIED.value,
    camp_status: str = CampaignStatus.PUBLISHED.value,
    member_status: str = CampaignMemberStatus.ACTIVE.value,
    banned: bool = False,
) -> tuple[Organization, User, Campaign, VideoSubmission]:
    now = datetime.now(UTC)
    owner = User(
        email=f"owner-{email}",
        password_hash="x",
        role=UserRole.AGENCY.value,
        status=UserStatus.ACTIVE.value,
        confirmed_adult_18_plus=True,
    )
    creator = User(
        email=email,
        password_hash="x",
        role=UserRole.CREATOR.value,
        status=UserStatus.ACTIVE.value,
        confirmed_adult_18_plus=True,
    )
    db.add_all([owner, creator])
    db.flush()

    org = Organization(
        legal_name=f"Org {slug}",
        slug=f"org-{slug}",
        business_email=owner.email,
        contact_person="Owner",
        verification_status=org_status,
    )
    db.add(org)
    db.flush()

    if banned:
        db.add(
            OrganizationCreatorBan(
                organization_id=org.id,
                creator_user_id=creator.id,
                banned_by=owner.id,
                reason="Test ban",
            )
        )

    if bio_verified:
        db.add(
            SocialAccount(
                creator_user_id=creator.id,
                platform=SocialPlatform.YOUTUBE.value,
                platform_account_id=f"UC_{slug}",
                authorization_status=SocialAuthStatus.CONNECTED.value,
                bio_verification_status="verified",
                bio_verified_at=now,
            )
        )

    camp = Campaign(
        organization_id=org.id,
        title=f"Camp {slug}",
        slug=slug,
        description="Desc",
        objective="Obj",
        platform=CampaignPlatform.YOUTUBE.value,
        content_type="video",
        target_audience="all",
        category="Tech",
        required_deliverables="1 url",
        creator_eligibility="18+",
        required_hashtags=[],
        required_mentions=[],
        content_guidelines="Clean",
        compensation_type=CompensationType.PERFORMANCE_BASED.value,
        compensation_amount=Decimal("10.00"),
        currency="USD",
        max_creator_slots=5,
        applications_open_at=now - timedelta(days=5),
        application_deadline=now + timedelta(days=5),
        campaign_start_at=now - timedelta(days=4),
        campaign_end_at=now + timedelta(days=10),
        submission_deadline=now + timedelta(days=8),
        status=camp_status,
        created_by=owner.id,
    )
    db.add(camp)
    db.flush()

    app_row = CampaignApplication(
        campaign_id=camp.id,
        organization_id=org.id,
        creator_user_id=creator.id,
        message="Apply",
        status=ApplicationStatus.ACCEPTED.value,
    )
    db.add(app_row)
    db.flush()

    member = CampaignMember(
        campaign_id=camp.id,
        organization_id=org.id,
        creator_user_id=creator.id,
        application_id=app_row.id,
        status=member_status,
    )
    db.add(member)
    db.flush()

    sub = VideoSubmission(
        campaign_member_id=member.id,
        campaign_id=camp.id,
        organization_id=org.id,
        creator_user_id=creator.id,
        platform=SocialPlatform.YOUTUBE.value,
        current_version_number=1,
        status=sub_status,
        ownership_status=ownership_status,
    )
    db.add(sub)
    db.flush()

    db.add(
        SubmissionVersion(
            submission_id=sub.id,
            version_number=1,
            original_url=video_url,
            normalized_url=video_url,
            platform_video_id=slug,
            created_by=creator.id,
        )
    )
    db.commit()
    return org, creator, camp, sub


def test_demo_seed_isolation_and_wipe(db_session: Session, monkeypatch) -> None:
    """4-month demo dataset populates all 3 authenticity states, trends, and stays hidden unless enabled."""
    summary = seed_demo_dataset(db_session)
    assert summary["submissions"] == 10
    assert summary["platform_rows"] == 1

    demo_auth_rows = db_session.scalars(
        select(GoldSubmissionAuthenticity).where(
            GoldSubmissionAuthenticity.data_mode == AnalyticsDataMode.DEMO.value
        )
    ).all()
    statuses = {r.authenticity_status for r in demo_auth_rows}
    assert statuses == {
        AuthenticityStatus.ELIGIBLE.value,
        AuthenticityStatus.PENDING_VERIFICATION.value,
        AuthenticityStatus.ON_HOLD.value,
    }

    # Prod summary must remain completely empty (demo_only NEVER leaks into prod).
    recompute_gold_summaries(db_session, data_mode=AnalyticsDataMode.PROD.value)
    prod_count = db_session.scalar(
        select(func.count()).select_from(GoldSubmissionAuthenticity).where(
            GoldSubmissionAuthenticity.data_mode == AnalyticsDataMode.PROD.value
        )
    )
    assert prod_count == 0

    # With DASHBOARD_ALLOW_DEMO_DATA=false (default), dashboards MUST NOT return demo data.
    monkeypatch.setenv("DASHBOARD_ALLOW_DEMO_DATA", "false")
    get_settings.cache_clear()
    admin_off = get_admin_dashboard(db_session)
    assert admin_off["is_demo_data"] is False
    assert admin_off["authenticity_rows"] == []
    assert admin_off["monthly_trend"] == []

    # When explicitly enabled, dashboards expose clearly flagged 4-month demo_only Gold summaries.
    monkeypatch.setenv("DASHBOARD_ALLOW_DEMO_DATA", "true")
    get_settings.cache_clear()
    admin_on = get_admin_dashboard(db_session)
    assert admin_on["is_demo_data"] is True
    assert admin_on["authenticity_summary"]["eligible_submissions"] == 5
    assert admin_on["authenticity_summary"]["pending_submissions"] == 3
    assert admin_on["authenticity_summary"]["on_hold_submissions"] == 2
    assert admin_on["authenticity_summary"]["eligible_amount"] > 0
    assert admin_on["authenticity_summary"]["on_hold_amount"] > 0
    assert len(admin_on["monthly_trend"]) >= 3
    assert {p["platform"] for p in admin_on["platform_breakdown"]} == {
        "youtube",
        "instagram",
        "tiktok",
    }

    # Real org/creator with no prod rows see clearly flagged sandbox preview when allowed.
    other_org = Organization(
        legal_name="Real Empty Org",
        slug="real-empty-org",
        business_email="real@example.com",
        contact_person="Real Owner",
    )
    other_creator = User(
        email="real-creator@example.com",
        password_hash="x",
        role=UserRole.CREATOR.value,
        status=UserStatus.ACTIVE.value,
        confirmed_adult_18_plus=True,
    )
    db_session.add_all([other_org, other_creator])
    db_session.commit()

    agency_on = get_agency_dashboard(db_session, organization_ids=(other_org.id,))
    assert agency_on["is_demo_data"] is True
    assert len(agency_on["authenticity_rows"]) == 10

    creator_on = get_creator_dashboard(db_session, creator_user_id=other_creator.id)
    assert creator_on["is_demo_data"] is True
    assert creator_on["authenticity_summary"]["eligible_amount"] > 0

    # Wipe removes 100% of demo rows cleanly.
    wipe_demo_dataset(db_session)
    assert db_session.scalar(select(func.count()).select_from(GoldSubmissionAuthenticity)) == 0
    assert db_session.scalar(select(func.count()).select_from(GoldCreatorEarningsSummary)) == 0
    assert db_session.scalar(select(func.count()).select_from(GoldAgencyPerformanceSummary)) == 0
    assert db_session.scalar(select(func.count()).select_from(GoldPlatformOverviewSummary)) == 0
    assert db_session.scalar(select(func.count()).select_from(VideoMetricSnapshot)) == 0
    assert db_session.scalar(select(func.count()).select_from(AbuseReport)) == 0


def test_five_deterministic_authenticity_checks_in_prod(db_session: Session) -> None:
    """Verify eligible, pending_verification, and on_hold transitions across all 5 checks."""
    now = datetime.now(UTC)

    # 1. Clean eligible submission ($10 CPM * 12,000 views = $120.00 eligible)
    _, _, _, sub_ok = _make_prod_submission(
        db_session,
        slug="prod-ok",
        email="ok@example.com",
        video_url="https://www.youtube.com/watch?v=PROD_OK_1",
    )
    db_session.add(
        VideoMetricSnapshot(
            submission_id=sub_ok.id,
            platform=SocialPlatform.YOUTUBE.value,
            platform_video_id="PROD_OK_1",
            metric_name="views",
            metric_value=Decimal(12000),
            captured_at=now - timedelta(hours=2),
            provider="youtube_data_api",
            verification_status=MetricVerificationStatus.API_VERIFIED.value,
            authorization_source="youtube_api_key",
            ingestion_key="prod:ok:views:1",
        )
    )
    db_session.add(
        VideoMetricSnapshot(
            submission_id=sub_ok.id,
            platform=SocialPlatform.YOUTUBE.value,
            platform_video_id="PROD_OK_1",
            metric_name="likes",
            metric_value=Decimal(450),
            captured_at=now - timedelta(hours=2),
            provider="youtube_data_api",
            verification_status=MetricVerificationStatus.API_VERIFIED.value,
            authorization_source="youtube_api_key",
            ingestion_key="prod:ok:likes:1",
        )
    )

    # 2. Stale snapshot -> ON_HOLD
    _, _, _, sub_stale = _make_prod_submission(
        db_session,
        slug="prod-stale",
        email="stale@example.com",
        video_url="https://www.youtube.com/watch?v=PROD_STALE_2",
    )
    db_session.add(
        VideoMetricSnapshot(
            submission_id=sub_stale.id,
            platform=SocialPlatform.YOUTUBE.value,
            platform_video_id="PROD_STALE_2",
            metric_name="views",
            metric_value=Decimal(5000),
            captured_at=now - timedelta(days=30),
            provider="youtube_data_api",
            verification_status=MetricVerificationStatus.API_VERIFIED.value,
            authorization_source="youtube_api_key",
            ingestion_key="prod:stale:views:1",
        )
    )

    # 3. Banned creator + open abuse report -> ON_HOLD
    _, c_ban, _, sub_ban = _make_prod_submission(
        db_session,
        slug="prod-ban",
        email="ban@example.com",
        video_url="https://www.youtube.com/watch?v=PROD_BAN_3",
        banned=True,
    )
    db_session.add(
        AbuseReport(
            reporter_user_id=c_ban.id,
            target_type="submission",
            target_id=str(sub_ban.id),
            reason="Suspicious views",
            status=AbuseReportStatus.OPEN.value,
        )
    )

    # 4. Pending verification (creator_reported metric is untrusted in prod)
    _, _, _, sub_untrusted = _make_prod_submission(
        db_session,
        slug="prod-untrusted",
        email="untrusted@example.com",
        video_url="https://www.youtube.com/watch?v=PROD_UNTRUSTED_4",
    )
    db_session.add(
        VideoMetricSnapshot(
            submission_id=sub_untrusted.id,
            platform=SocialPlatform.YOUTUBE.value,
            platform_video_id="PROD_UNTRUSTED_4",
            metric_name="views",
            metric_value=Decimal(9000),
            captured_at=now - timedelta(hours=1),
            provider="creator_manual",
            verification_status=MetricVerificationStatus.CREATOR_REPORTED.value,
            authorization_source="creator_reported",
            ingestion_key="prod:untrusted:views:1",
        )
    )
    db_session.commit()

    recompute_gold_summaries(db_session, data_mode=AnalyticsDataMode.PROD.value, as_of=now)

    def _get(sub_id):
        return db_session.scalar(
            select(GoldSubmissionAuthenticity).where(
                GoldSubmissionAuthenticity.submission_id == sub_id,
                GoldSubmissionAuthenticity.data_mode == AnalyticsDataMode.PROD.value,
            )
        )

    r_ok = _get(sub_ok.id)
    assert r_ok.authenticity_status == AuthenticityStatus.ELIGIBLE.value
    assert r_ok.eligible_amount == Decimal("120.00")

    r_stale = _get(sub_stale.id)
    assert r_stale.authenticity_status == AuthenticityStatus.ON_HOLD.value
    assert "stale_metric_snapshot" in r_stale.hold_reasons
    assert r_stale.eligible_amount is None

    r_ban = _get(sub_ban.id)
    assert r_ban.authenticity_status == AuthenticityStatus.ON_HOLD.value
    assert "creator_banned_by_agency" in r_ban.hold_reasons
    assert "open_abuse_report" in r_ban.hold_reasons
    assert r_ban.eligible_amount is None

    r_untrusted = _get(sub_untrusted.id)
    assert r_untrusted.authenticity_status == AuthenticityStatus.PENDING_VERIFICATION.value
    assert r_untrusted.check_trusted_metric_source is False
    assert r_untrusted.eligible_amount is None
