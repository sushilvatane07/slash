"""Isolated DEMO / sandbox dataset seeder and wiper (`verification_status='demo_only'`).

Strictly separated from production analytics:
- Every demo user email ends with `@demo.slash.local`.
- Every demo campaign slug starts with `demo-`.
- Every demo metric snapshot uses `verification_status="demo_only"`, `provider="demo_seed"`,
  and an `ingestion_key` prefixed with `demo:`.
- Gold summaries are written ONLY with `data_mode="demo"`.
- Remove 100% of demo data in one step with `--wipe`.
"""

import argparse
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import get_session_factory
from app.models.analytics import (
    GoldAgencyPerformanceSummary,
    GoldCreatorEarningsSummary,
    GoldPlatformOverviewSummary,
    GoldSubmissionAuthenticity,
    VideoMetricSnapshot,
)
from app.models.campaigns import Campaign, CampaignApplication, CampaignMember
from app.models.enums import (
    AgencyMemberRole,
    AgencyVerificationStatus,
    AnalyticsDataMode,
    ApplicationStatus,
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
from app.models.identity import (
    CreatorProfile,
    Organization,
    OrganizationMembership,
    SocialAccount,
    User,
)
from app.models.submissions import SubmissionReview, SubmissionVersion, VideoSubmission
from app.services.authenticity_service import (
    DEMO_EMAIL_SUFFIX,
    DEMO_SLUG_PREFIX,
    recompute_gold_summaries,
)


def wipe_demo_dataset(db: Session) -> dict[str, int]:
    """Delete all isolated demo records and `data_mode='demo'` Gold summaries."""
    deleted_counts: dict[str, int] = {}

    for model in (
        GoldSubmissionAuthenticity,
        GoldCreatorEarningsSummary,
        GoldAgencyPerformanceSummary,
        GoldPlatformOverviewSummary,
    ):
        res = db.execute(delete(model).where(model.data_mode == AnalyticsDataMode.DEMO.value))
        deleted_counts[model.__tablename__] = res.rowcount or 0

    demo_user_ids = list(
        db.scalars(select(User.id).where(User.email.like(f"%{DEMO_EMAIL_SUFFIX}"))).all()
    )
    demo_org_ids = list(
        db.scalars(select(Organization.id).where(Organization.slug.like(f"{DEMO_SLUG_PREFIX}%"))).all()
    )
    demo_camp_ids = list(
        db.scalars(select(Campaign.id).where(Campaign.slug.like(f"{DEMO_SLUG_PREFIX}%"))).all()
    )
    demo_sub_ids: list = []
    if demo_camp_ids or demo_user_ids:
        q = select(VideoSubmission.id)
        if demo_camp_ids and demo_user_ids:
            q = q.where(
                VideoSubmission.campaign_id.in_(demo_camp_ids)
                | VideoSubmission.creator_user_id.in_(demo_user_ids)
            )
        elif demo_camp_ids:
            q = q.where(VideoSubmission.campaign_id.in_(demo_camp_ids))
        else:
            q = q.where(VideoSubmission.creator_user_id.in_(demo_user_ids))
        demo_sub_ids = list(db.scalars(q).all())

    res = db.execute(
        delete(VideoMetricSnapshot).where(
            VideoMetricSnapshot.ingestion_key.like("demo:%")
            | VideoMetricSnapshot.verification_status.in_([MetricVerificationStatus.DEMO_ONLY.value])
        )
    )
    deleted_counts["video_metric_snapshots"] = res.rowcount or 0

    if demo_sub_ids:
        db.execute(delete(SubmissionReview).where(SubmissionReview.submission_id.in_(demo_sub_ids)))
        db.execute(delete(SubmissionVersion).where(SubmissionVersion.submission_id.in_(demo_sub_ids)))
        res = db.execute(delete(VideoSubmission).where(VideoSubmission.id.in_(demo_sub_ids)))
        deleted_counts["video_submissions"] = res.rowcount or 0

    if demo_camp_ids:
        db.execute(delete(CampaignMember).where(CampaignMember.campaign_id.in_(demo_camp_ids)))
        db.execute(
            delete(CampaignApplication).where(CampaignApplication.campaign_id.in_(demo_camp_ids))
        )
        res = db.execute(delete(Campaign).where(Campaign.id.in_(demo_camp_ids)))
        deleted_counts["campaigns"] = res.rowcount or 0

    if demo_user_ids:
        db.execute(delete(SocialAccount).where(SocialAccount.creator_user_id.in_(demo_user_ids)))
        db.execute(delete(CreatorProfile).where(CreatorProfile.user_id.in_(demo_user_ids)))
        db.execute(
            delete(OrganizationMembership).where(OrganizationMembership.user_id.in_(demo_user_ids))
        )

    if demo_org_ids:
        db.execute(
            delete(OrganizationMembership).where(OrganizationMembership.organization_id.in_(demo_org_ids))
        )
        res = db.execute(delete(Organization).where(Organization.id.in_(demo_org_ids)))
        deleted_counts["organizations"] = res.rowcount or 0

    if demo_user_ids:
        res = db.execute(delete(User).where(User.id.in_(demo_user_ids)))
        deleted_counts["users"] = res.rowcount or 0

    db.commit()
    return deleted_counts


def seed_demo_dataset(db: Session, *, as_of: datetime | None = None) -> dict[str, int]:
    """Idempotently replace the demo dataset and compute `data_mode='demo'` Gold summaries."""
    wipe_demo_dataset(db)

    now = as_of or datetime.now(UTC)
    day_prev = now - timedelta(days=2)
    day_curr = now - timedelta(hours=3)

    # Demo identities (random unrecoverable passwords; sandbox accounts only)
    agency_user = User(
        email=f"agency{DEMO_EMAIL_SUFFIX}",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        role=UserRole.AGENCY.value,
        status=UserStatus.ACTIVE.value,
        email_verified_at=now,
        confirmed_adult_18_plus=True,
        confirmed_adult_at=now,
        policy_acknowledged_at=now,
        policy_version="demo-sandbox",
    )
    creator_a = User(
        email=f"creator.a{DEMO_EMAIL_SUFFIX}",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        role=UserRole.CREATOR.value,
        status=UserStatus.ACTIVE.value,
        email_verified_at=now,
        confirmed_adult_18_plus=True,
        confirmed_adult_at=now,
        policy_acknowledged_at=now,
        policy_version="demo-sandbox",
    )
    creator_b = User(
        email=f"creator.b{DEMO_EMAIL_SUFFIX}",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        role=UserRole.CREATOR.value,
        status=UserStatus.ACTIVE.value,
        email_verified_at=now,
        confirmed_adult_18_plus=True,
        confirmed_adult_at=now,
        policy_acknowledged_at=now,
        policy_version="demo-sandbox",
    )
    db.add_all([agency_user, creator_a, creator_b])
    db.flush()

    demo_org = Organization(
        legal_name="Demo Sandbox Agency",
        slug=f"{DEMO_SLUG_PREFIX}sandbox-agency",
        website="https://demo.invalid",
        business_email=agency_user.email,
        contact_person="Demo Owner",
        description="Isolated sandbox agency used strictly for demo_only analytics previews.",
        verification_status=AgencyVerificationStatus.VERIFIED.value,
        verified_at=now,
        verification_comment="Sandbox demo organization",
    )
    db.add(demo_org)
    db.flush()

    db.add(
        OrganizationMembership(
            organization_id=demo_org.id,
            user_id=agency_user.id,
            member_role=AgencyMemberRole.OWNER.value,
        )
    )
    db.add_all(
        [
            CreatorProfile(
                user_id=creator_a.id,
                display_name="Demo Creator A",
                bio="Sandbox creator with verified YouTube ownership.",
                country_code="US",
                niches=["tech", "reviews"],
                onboarding_completed_at=now,
            ),
            CreatorProfile(
                user_id=creator_b.id,
                display_name="Demo Creator B",
                bio="Sandbox creator demonstrating pending and on-hold checks.",
                country_code="US",
                niches=["lifestyle", "shorts"],
                onboarding_completed_at=now,
            ),
        ]
    )

    # Verified social account for Creator A (passes ownership check)
    # Verified social account for Creator B on YouTube for the on-hold spike example
    db.add_all(
        [
            SocialAccount(
                creator_user_id=creator_a.id,
                platform=SocialPlatform.YOUTUBE.value,
                platform_account_id="UC_DEMO_CREATOR_A_001",
                handle="@demo_creator_a",
                channel_url="https://www.youtube.com/channel/UC_DEMO_CREATOR_A_001",
                authorization_status=SocialAuthStatus.CONNECTED.value,
                bio_verification_code="SLASH-DEMO-CREATORA",
                bio_verification_status="verified",
                bio_verified_at=day_prev,
                bio_verified_method="demo_sandbox",
            ),
            SocialAccount(
                creator_user_id=creator_b.id,
                platform=SocialPlatform.YOUTUBE.value,
                platform_account_id="UC_DEMO_CREATOR_B_002",
                handle="@demo_creator_b",
                channel_url="https://www.youtube.com/channel/UC_DEMO_CREATOR_B_002",
                authorization_status=SocialAuthStatus.CONNECTED.value,
                bio_verification_code="SLASH-DEMO-CREATORB",
                bio_verification_status="verified",
                bio_verified_at=day_prev,
                bio_verified_method="demo_sandbox",
            ),
        ]
    )

    # Two demo campaigns: 1 CPM (performance_based), 1 Fixed
    camp_cpm = Campaign(
        organization_id=demo_org.id,
        title="Demo YouTube Review Launch",
        slug=f"{DEMO_SLUG_PREFIX}youtube-review-launch",
        description="Sandbox campaign (demo_only) illustrating CPM-based authenticity gating.",
        objective="Product walkthrough video performance (sandbox)",
        platform=CampaignPlatform.YOUTUBE.value,
        content_type="YouTube video",
        target_audience="Tech viewers",
        category="Technology",
        required_deliverables="1 published YouTube video URL",
        creator_eligibility="Verified YouTube channel",
        required_hashtags=["#Demo"],
        required_mentions=[],
        content_guidelines="Sandbox demo guidelines",
        compensation_type=CompensationType.PERFORMANCE_BASED.value,
        compensation_amount=Decimal("12.00"),  # $12 CPM
        currency="USD",
        compensation_details="Sandbox CPM: $12.00 per 1,000 verified views.",
        max_creator_slots=5,
        applications_open_at=now - timedelta(days=10),
        application_deadline=now + timedelta(days=10),
        campaign_start_at=now - timedelta(days=7),
        campaign_end_at=now + timedelta(days=20),
        submission_deadline=now + timedelta(days=15),
        status=CampaignStatus.PUBLISHED.value,
        created_by=agency_user.id,
        published_at=now - timedelta(days=9),
    )
    camp_fixed = Campaign(
        organization_id=demo_org.id,
        title="Demo Fixed Video Sprint",
        slug=f"{DEMO_SLUG_PREFIX}fixed-video-sprint",
        description="Sandbox campaign (demo_only) illustrating fixed payout hold on anomaly.",
        objective="Short-form video launch (sandbox)",
        platform=CampaignPlatform.YOUTUBE.value,
        content_type="YouTube Short",
        target_audience="General audience",
        category="Lifestyle",
        required_deliverables="1 published YouTube Short URL",
        creator_eligibility="Verified YouTube channel",
        required_hashtags=["#DemoSprint"],
        required_mentions=[],
        content_guidelines="Sandbox demo guidelines",
        compensation_type=CompensationType.FIXED.value,
        compensation_amount=Decimal("250.00"),
        currency="USD",
        compensation_details="Sandbox fixed payout: $250.00 after authenticity checks pass.",
        max_creator_slots=5,
        applications_open_at=now - timedelta(days=10),
        application_deadline=now + timedelta(days=10),
        campaign_start_at=now - timedelta(days=7),
        campaign_end_at=now + timedelta(days=20),
        submission_deadline=now + timedelta(days=15),
        status=CampaignStatus.PUBLISHED.value,
        created_by=agency_user.id,
        published_at=now - timedelta(days=9),
    )
    db.add_all([camp_cpm, camp_fixed])
    db.flush()

    def _add_submission(
        *,
        camp: Campaign,
        creator: User,
        video_id: str,
        owner_channel_id: str | None,
        ownership_status: str,
        sub_status: str = SubmissionStatus.APPROVED.value,
    ) -> VideoSubmission:
        app_row = CampaignApplication(
            campaign_id=camp.id,
            organization_id=demo_org.id,
            creator_user_id=creator.id,
            message="Demo application (sandbox)",
            status=ApplicationStatus.ACCEPTED.value,
            applied_at=day_prev,
            reviewed_at=day_prev,
            reviewed_by=agency_user.id,
        )
        db.add(app_row)
        db.flush()

        member = CampaignMember(
            campaign_id=camp.id,
            organization_id=demo_org.id,
            creator_user_id=creator.id,
            application_id=app_row.id,
            status=CampaignMemberStatus.ACTIVE.value,
            joined_at=day_prev,
        )
        db.add(member)
        db.flush()

        sub = VideoSubmission(
            campaign_member_id=member.id,
            campaign_id=camp.id,
            organization_id=demo_org.id,
            creator_user_id=creator.id,
            platform=SocialPlatform.YOUTUBE.value,
            current_version_number=1,
            status=sub_status,
            submitted_at=day_prev,
            owner_channel_id=owner_channel_id,
            ownership_status=ownership_status,
            last_stats_sync_at=day_curr,
            last_stats_sync_status="demo_only",
        )
        db.add(sub)
        db.flush()

        ver = SubmissionVersion(
            submission_id=sub.id,
            version_number=1,
            original_url=f"https://www.youtube.com/watch?v={video_id}",
            normalized_url=f"https://www.youtube.com/watch?v={video_id}",
            platform_video_id=video_id,
            created_by=creator.id,
            created_at=day_prev,
        )
        db.add(ver)
        db.flush()

        if sub_status == SubmissionStatus.APPROVED.value:
            db.add(
                SubmissionReview(
                    submission_id=sub.id,
                    submission_version_id=ver.id,
                    reviewer_user_id=agency_user.id,
                    previous_status=SubmissionStatus.SUBMITTED.value,
                    new_status=SubmissionStatus.APPROVED.value,
                    comment="Approved in sandbox demo dataset",
                    reviewed_at=day_prev,
                )
            )
        return sub

    # 1. ELIGIBLE: all 5 checks pass ($174.00 eligible at $12 CPM on 14,500 views)
    sub_eligible = _add_submission(
        camp=camp_cpm,
        creator=creator_a,
        video_id="DEMO_ELIG_01",
        owner_channel_id="UC_DEMO_CREATOR_A_001",
        ownership_status="verified_owner",
    )

    # 2. PENDING VERIFICATION: ownership not verified ($98.40 estimated only, NOT eligible)
    sub_pending = _add_submission(
        camp=camp_cpm,
        creator=creator_b,
        video_id="DEMO_PEND_02",
        owner_channel_id="UC_UNMATCHED_999",
        ownership_status="owner_mismatch",
    )

    # 3. ON HOLD: suspicious 900% view spike with flat likes/comments ($250.00 on hold)
    sub_on_hold = _add_submission(
        camp=camp_fixed,
        creator=creator_b,
        video_id="DEMO_HOLD_03",
        owner_channel_id="UC_DEMO_CREATOR_B_002",
        ownership_status="verified_owner",
    )

    def _add_snaps(sub: VideoSubmission, video_id: str, ts: datetime, tag: str, metrics: dict[str, int]) -> None:
        for name, val in metrics.items():
            db.add(
                VideoMetricSnapshot(
                    submission_id=sub.id,
                    platform=SocialPlatform.YOUTUBE.value,
                    platform_video_id=video_id,
                    metric_name=name,
                    metric_value=Decimal(val),
                    captured_at=ts,
                    provider="demo_seed",
                    verification_status=MetricVerificationStatus.DEMO_ONLY.value,
                    authorization_source="demo_sandbox",
                    ingestion_key=f"demo:{video_id}:{name}:{tag}",
                )
            )

    # Healthy organic growth on Eligible submission
    _add_snaps(sub_eligible, "DEMO_ELIG_01", day_prev, "t0", {"views": 10000, "likes": 620, "comments": 42, "shares": 28})
    _add_snaps(sub_eligible, "DEMO_ELIG_01", day_curr, "t1", {"views": 14500, "likes": 910, "comments": 68, "shares": 45})

    # Normal metrics on Pending Verification submission (ownership mismatch blocks eligibility)
    _add_snaps(sub_pending, "DEMO_PEND_02", day_prev, "t0", {"views": 6000, "likes": 290, "comments": 19, "shares": 10})
    _add_snaps(sub_pending, "DEMO_PEND_02", day_curr, "t1", {"views": 8200, "likes": 410, "comments": 25, "shares": 14})

    # Anomalous 900% view spike with completely flat likes/comments on On Hold submission
    _add_snaps(sub_on_hold, "DEMO_HOLD_03", day_prev, "t0", {"views": 2000, "likes": 15, "comments": 1, "shares": 0})
    _add_snaps(sub_on_hold, "DEMO_HOLD_03", day_curr, "t1", {"views": 20000, "likes": 15, "comments": 1, "shares": 0})

    db.commit()
    return recompute_gold_summaries(db, data_mode=AnalyticsDataMode.DEMO.value, as_of=now)


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed or wipe isolated SLASH demo_only analytics data.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--seed", action="store_true", help="Replace demo dataset and recompute demo Gold summaries")
    group.add_argument("--wipe", action="store_true", help="Delete 100% of demo_only rows and demo Gold summaries")
    args = parser.parse_args()

    session_local = get_session_factory()
    with session_local() as db:
        if args.seed:
            summary = seed_demo_dataset(db)
            print(f"Seeded demo_only dataset and recomputed Gold summaries: {summary}")
        else:
            deleted = wipe_demo_dataset(db)
            print(f"Wiped demo_only dataset: {deleted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
