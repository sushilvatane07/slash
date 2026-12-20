"""Isolated 4-month DEMO / sandbox dataset seeder and wiper (`verification_status='demo_only'`).

Strictly separated from production analytics:
- Every demo user email ends with `@demo.slash.local`.
- Every demo campaign and organization slug starts with `demo-`.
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
    AbuseReportStatus,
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
from app.models.platform import AbuseReport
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

    if demo_user_ids:
        res = db.execute(delete(AbuseReport).where(AbuseReport.reporter_user_id.in_(demo_user_ids)))
        deleted_counts["abuse_reports"] = res.rowcount or 0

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


def _make_user(email: str, role: str, now: datetime) -> User:
    return User(
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(24)),
        role=role,
        status=UserStatus.ACTIVE.value,
        email_verified_at=now,
        confirmed_adult_18_plus=True,
        confirmed_adult_at=now,
        policy_acknowledged_at=now,
        policy_version="demo-sandbox",
    )


def seed_demo_dataset(db: Session, *, as_of: datetime | None = None) -> dict[str, int]:
    """Idempotently replace the 4-month demo dataset and compute `data_mode='demo'` Gold summaries."""
    wipe_demo_dataset(db)

    now = as_of or datetime.now(UTC)
    m_3_ago = now - timedelta(days=105)
    m_2_ago = now - timedelta(days=75)
    m_1_ago = now - timedelta(days=45)
    m_cur_early = now - timedelta(days=15)
    d_prev = now - timedelta(days=2)
    d_curr = now - timedelta(hours=3)
    d_stale = now - timedelta(days=21)

    # ---- Demo Identities (3 agencies, 5 creators) ----
    agency_alpha_user = _make_user(f"agency{DEMO_EMAIL_SUFFIX}", UserRole.AGENCY.value, m_3_ago)
    agency_north_user = _make_user(f"north{DEMO_EMAIL_SUFFIX}", UserRole.AGENCY.value, m_2_ago)
    agency_pending_user = _make_user(f"pending{DEMO_EMAIL_SUFFIX}", UserRole.AGENCY.value, d_prev)

    creator_a = _make_user(f"creator.a{DEMO_EMAIL_SUFFIX}", UserRole.CREATOR.value, m_3_ago)
    creator_b = _make_user(f"creator.b{DEMO_EMAIL_SUFFIX}", UserRole.CREATOR.value, m_3_ago)
    creator_c = _make_user(f"creator.c{DEMO_EMAIL_SUFFIX}", UserRole.CREATOR.value, m_2_ago)
    creator_d = _make_user(f"creator.d{DEMO_EMAIL_SUFFIX}", UserRole.CREATOR.value, m_1_ago)
    creator_e = _make_user(f"creator.e{DEMO_EMAIL_SUFFIX}", UserRole.CREATOR.value, m_cur_early)

    db.add_all(
        [
            agency_alpha_user,
            agency_north_user,
            agency_pending_user,
            creator_a,
            creator_b,
            creator_c,
            creator_d,
            creator_e,
        ]
    )
    db.flush()

    org_alpha = Organization(
        legal_name="Demo Sandbox Agency",
        slug=f"{DEMO_SLUG_PREFIX}sandbox-agency",
        website="https://demo.invalid",
        business_email=agency_alpha_user.email,
        contact_person="Maya Lin",
        description="Verified sandbox agency running YouTube and Instagram campaigns.",
        verification_status=AgencyVerificationStatus.VERIFIED.value,
        verified_at=m_3_ago,
        verification_comment="Sandbox verified agency",
    )
    org_north = Organization(
        legal_name="Demo North Media",
        slug=f"{DEMO_SLUG_PREFIX}north-media",
        website="https://north-demo.invalid",
        business_email=agency_north_user.email,
        contact_person="Sam Patel",
        description="Verified sandbox agency specializing in multi-platform product launches.",
        verification_status=AgencyVerificationStatus.VERIFIED.value,
        verified_at=m_2_ago,
        verification_comment="Sandbox verified agency",
    )
    org_pending = Organization(
        legal_name="Demo Harbor Collective",
        slug=f"{DEMO_SLUG_PREFIX}harbor-collective",
        website="https://harbor-demo.invalid",
        business_email=agency_pending_user.email,
        contact_person="Elena Cruz",
        description="Pending sandbox agency for testing the admin verification queue.",
        verification_status=AgencyVerificationStatus.PENDING.value,
    )
    db.add_all([org_alpha, org_north, org_pending])
    db.flush()

    db.add_all(
        [
            OrganizationMembership(organization_id=org_alpha.id, user_id=agency_alpha_user.id, member_role=AgencyMemberRole.OWNER.value),
            OrganizationMembership(organization_id=org_north.id, user_id=agency_north_user.id, member_role=AgencyMemberRole.OWNER.value),
            OrganizationMembership(organization_id=org_pending.id, user_id=agency_pending_user.id, member_role=AgencyMemberRole.OWNER.value),
            CreatorProfile(user_id=creator_a.id, display_name="Demo Creator A", bio="Tech walkthroughs and hardware reviews.", country_code="US", niches=["tech", "reviews"], onboarding_completed_at=m_3_ago),
            CreatorProfile(user_id=creator_b.id, display_name="Demo Creator B", bio="Short-form lifestyle and creator economy clips.", country_code="IN", niches=["lifestyle", "shorts"], onboarding_completed_at=m_3_ago),
            CreatorProfile(user_id=creator_c.id, display_name="Demo Creator C", bio="Product design reels and workflow breakdowns.", country_code="GB", niches=["design", "productivity"], onboarding_completed_at=m_2_ago),
            CreatorProfile(user_id=creator_d.id, display_name="Demo Creator D", bio="Audio gear tutorials and studio tours.", country_code="CA", niches=["audio", "tech"], onboarding_completed_at=m_1_ago),
            CreatorProfile(user_id=creator_e.id, display_name="Demo Creator E", bio="Travel and daily vlog creator.", country_code="AU", niches=["travel", "vlog"], onboarding_completed_at=m_cur_early),
        ]
    )

    # Verified social accounts for ownership checks
    verified_specs = [
        (creator_a, SocialPlatform.YOUTUBE.value, "UC_DEMO_A_YT", "@demo_creator_a"),
        (creator_a, SocialPlatform.INSTAGRAM.value, "IG_DEMO_A_01", "@demo_creator_a"),
        (creator_b, SocialPlatform.YOUTUBE.value, "UC_DEMO_B_YT", "@demo_creator_b"),
        (creator_c, SocialPlatform.INSTAGRAM.value, "IG_DEMO_C_01", "@demo_creator_c"),
        (creator_c, SocialPlatform.TIKTOK.value, "TT_DEMO_C_01", "@demo_creator_c"),
        (creator_d, SocialPlatform.YOUTUBE.value, "UC_DEMO_D_YT", "@demo_creator_d"),
    ]
    for user, platform, acct_id, handle in verified_specs:
        db.add(
            SocialAccount(
                creator_user_id=user.id,
                platform=platform,
                platform_account_id=acct_id,
                handle=handle,
                authorization_status=SocialAuthStatus.CONNECTED.value,
                bio_verification_code=f"SLASH-DEMO-{acct_id}",
                bio_verification_status="verified",
                bio_verified_at=m_2_ago,
                bio_verified_method="demo_sandbox",
            )
        )

    # ---- 6 Campaigns spanning 4 months ----
    def _camp(
        *,
        org: Organization,
        creator: User,
        title: str,
        slug: str,
        platform: str,
        category: str,
        comp_type: str,
        comp_amount: Decimal,
        status: str,
        start_at: datetime,
        end_at: datetime,
        published_at: datetime | None,
    ) -> Campaign:
        return Campaign(
            organization_id=org.id,
            title=title,
            slug=f"{DEMO_SLUG_PREFIX}{slug}",
            description=f"Sandbox campaign ({title}) spanning 4 months of demo_only analytics.",
            objective="Creator video launch and tracked engagement (sandbox)",
            platform=platform,
            content_type="Published short or long-form video",
            target_audience="18+ engaged social audience",
            category=category,
            required_deliverables="1 published video URL",
            creator_eligibility="Verified channel ownership required for payout eligibility",
            required_hashtags=["#Demo"],
            required_mentions=[],
            content_guidelines="Sandbox demo guidelines",
            compensation_type=comp_type,
            compensation_amount=comp_amount,
            currency="USD",
            compensation_details=(
                f"Sandbox CPM: ${comp_amount:.2f} per 1,000 verified views."
                if comp_type == CompensationType.PERFORMANCE_BASED.value
                else f"Sandbox fixed fee: ${comp_amount:.2f} after 5 authenticity checks pass."
            ),
            max_creator_slots=8,
            applications_open_at=start_at - timedelta(days=10),
            application_deadline=end_at - timedelta(days=5),
            campaign_start_at=start_at,
            campaign_end_at=end_at,
            submission_deadline=end_at - timedelta(days=2),
            status=status,
            created_by=creator.id,
            published_at=published_at,
        )

    camp_q3_yt = _camp(
        org=org_alpha,
        creator=agency_alpha_user,
        title="Q3 Desk Setup Reviews",
        slug="q3-desk-setup",
        platform=CampaignPlatform.YOUTUBE.value,
        category="Technology",
        comp_type=CompensationType.PERFORMANCE_BASED.value,
        comp_amount=Decimal("10.00"),
        status=CampaignStatus.COMPLETED.value,
        start_at=m_3_ago,
        end_at=m_1_ago,
        published_at=m_3_ago,
    )
    camp_yt_launch = _camp(
        org=org_alpha,
        creator=agency_alpha_user,
        title="YouTube Review Launch",
        slug="youtube-review-launch",
        platform=CampaignPlatform.YOUTUBE.value,
        category="Technology",
        comp_type=CompensationType.PERFORMANCE_BASED.value,
        comp_amount=Decimal("12.00"),
        status=CampaignStatus.PUBLISHED.value,
        start_at=m_2_ago,
        end_at=now + timedelta(days=20),
        published_at=m_2_ago,
    )
    camp_fixed_sprint = _camp(
        org=org_alpha,
        creator=agency_alpha_user,
        title="Fixed Video Sprint",
        slug="fixed-video-sprint",
        platform=CampaignPlatform.YOUTUBE.value,
        category="Lifestyle",
        comp_type=CompensationType.FIXED.value,
        comp_amount=Decimal("250.00"),
        status=CampaignStatus.PUBLISHED.value,
        start_at=m_1_ago,
        end_at=now + timedelta(days=15),
        published_at=m_1_ago,
    )
    camp_ig_design = _camp(
        org=org_north,
        creator=agency_north_user,
        title="Design Workflow Reels",
        slug="design-workflow-reels",
        platform=CampaignPlatform.INSTAGRAM.value,
        category="Design",
        comp_type=CompensationType.PERFORMANCE_BASED.value,
        comp_amount=Decimal("15.00"),
        status=CampaignStatus.ACTIVE.value,
        start_at=m_2_ago,
        end_at=now + timedelta(days=30),
        published_at=m_2_ago,
    )
    camp_tt_sound = _camp(
        org=org_north,
        creator=agency_north_user,
        title="TikTok Audio Challenge",
        slug="tiktok-audio-challenge",
        platform=CampaignPlatform.TIKTOK.value,
        category="Audio",
        comp_type=CompensationType.FIXED.value,
        comp_amount=Decimal("350.00"),
        status=CampaignStatus.ACTIVE.value,
        start_at=m_1_ago,
        end_at=now + timedelta(days=25),
        published_at=m_1_ago,
    )
    camp_draft = _camp(
        org=org_alpha,
        creator=agency_alpha_user,
        title="Q1 Studio Series (Draft)",
        slug="q1-studio-series-draft",
        platform=CampaignPlatform.MULTI.value,
        category="Technology",
        comp_type=CompensationType.FIXED.value,
        comp_amount=Decimal("400.00"),
        status=CampaignStatus.DRAFT.value,
        start_at=now + timedelta(days=5),
        end_at=now + timedelta(days=45),
        published_at=None,
    )
    db.add_all([camp_q3_yt, camp_yt_launch, camp_fixed_sprint, camp_ig_design, camp_tt_sound, camp_draft])
    db.flush()

    def _add_submission(
        *,
        org: Organization,
        reviewer: User,
        camp: Campaign,
        creator: User,
        platform: str,
        video_id: str,
        owner_channel_id: str | None,
        ownership_status: str,
        sub_status: str,
        submitted_at: datetime,
    ) -> VideoSubmission:
        app_row = CampaignApplication(
            campaign_id=camp.id,
            organization_id=org.id,
            creator_user_id=creator.id,
            message=f"Demo application for {camp.title}",
            status=ApplicationStatus.ACCEPTED.value,
            applied_at=submitted_at - timedelta(days=3),
            reviewed_at=submitted_at - timedelta(days=2),
            reviewed_by=reviewer.id,
        )
        db.add(app_row)
        db.flush()

        member = CampaignMember(
            campaign_id=camp.id,
            organization_id=org.id,
            creator_user_id=creator.id,
            application_id=app_row.id,
            status=CampaignMemberStatus.ACTIVE.value,
            joined_at=submitted_at - timedelta(days=2),
        )
        db.add(member)
        db.flush()

        sub = VideoSubmission(
            campaign_member_id=member.id,
            campaign_id=camp.id,
            organization_id=org.id,
            creator_user_id=creator.id,
            platform=platform,
            current_version_number=1,
            status=sub_status,
            submitted_at=submitted_at,
            owner_channel_id=owner_channel_id,
            ownership_status=ownership_status,
            last_stats_sync_at=d_curr,
            last_stats_sync_status="demo_only",
        )
        db.add(sub)
        db.flush()

        url_map = {
            SocialPlatform.YOUTUBE.value: f"https://www.youtube.com/watch?v={video_id}",
            SocialPlatform.INSTAGRAM.value: f"https://www.instagram.com/reel/{video_id}/",
            SocialPlatform.TIKTOK.value: f"https://www.tiktok.com/@demo/video/{video_id}",
        }
        ver = SubmissionVersion(
            submission_id=sub.id,
            version_number=1,
            original_url=url_map[platform],
            normalized_url=url_map[platform],
            platform_video_id=video_id,
            created_by=creator.id,
            created_at=submitted_at,
        )
        db.add(ver)
        db.flush()

        if sub_status in (
            SubmissionStatus.APPROVED.value,
            SubmissionStatus.CHANGES_REQUESTED.value,
        ):
            db.add(
                SubmissionReview(
                    submission_id=sub.id,
                    submission_version_id=ver.id,
                    reviewer_user_id=reviewer.id,
                    previous_status=SubmissionStatus.SUBMITTED.value,
                    new_status=sub_status,
                    comment=f"Sandbox review status: {sub_status}",
                    reviewed_at=submitted_at + timedelta(days=1),
                )
            )
        return sub

    def _add_snaps(
        sub: VideoSubmission,
        platform: str,
        video_id: str,
        points: list[tuple[datetime, str, dict[str, int]]],
    ) -> None:
        for ts, tag, metrics in points:
            for name, val in metrics.items():
                db.add(
                    VideoMetricSnapshot(
                        submission_id=sub.id,
                        platform=platform,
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

    # ---- 5 ELIGIBLE submissions with realistic 4-month historical curves ----
    s_elig_1 = _add_submission(
        org=org_alpha, reviewer=agency_alpha_user, camp=camp_q3_yt, creator=creator_a,
        platform=SocialPlatform.YOUTUBE.value, video_id="DEMO_Q3_A1",
        owner_channel_id="UC_DEMO_A_YT", ownership_status="verified_owner",
        sub_status=SubmissionStatus.APPROVED.value, submitted_at=m_3_ago,
    )
    _add_snaps(s_elig_1, SocialPlatform.YOUTUBE.value, "DEMO_Q3_A1", [
        (m_3_ago, "m3", {"views": 8400, "likes": 420, "comments": 31, "shares": 19}),
        (m_2_ago, "m2", {"views": 18200, "likes": 980, "comments": 74, "shares": 46}),
        (m_1_ago, "m1", {"views": 26500, "likes": 1490, "comments": 112, "shares": 72}),
        (m_cur_early, "mc", {"views": 31000, "likes": 1760, "comments": 129, "shares": 88}),
        (d_curr, "t1", {"views": 34200, "likes": 1940, "comments": 141, "shares": 95}),
    ])

    s_elig_2 = _add_submission(
        org=org_alpha, reviewer=agency_alpha_user, camp=camp_yt_launch, creator=creator_a,
        platform=SocialPlatform.YOUTUBE.value, video_id="DEMO_YT_A2",
        owner_channel_id="UC_DEMO_A_YT", ownership_status="verified_owner",
        sub_status=SubmissionStatus.APPROVED.value, submitted_at=m_2_ago,
    )
    _add_snaps(s_elig_2, SocialPlatform.YOUTUBE.value, "DEMO_YT_A2", [
        (m_2_ago, "m2", {"views": 5200, "likes": 310, "comments": 24, "shares": 14}),
        (m_1_ago, "m1", {"views": 12800, "likes": 780, "comments": 56, "shares": 39}),
        (m_cur_early, "mc", {"views": 19400, "likes": 1190, "comments": 82, "shares": 58}),
        (d_prev, "t0", {"views": 23100, "likes": 1420, "comments": 97, "shares": 66}),
        (d_curr, "t1", {"views": 26800, "likes": 1650, "comments": 118, "shares": 79}),
    ])

    s_elig_3 = _add_submission(
        org=org_north, reviewer=agency_north_user, camp=camp_ig_design, creator=creator_c,
        platform=SocialPlatform.INSTAGRAM.value, video_id="DEMO_IG_C3",
        owner_channel_id="IG_DEMO_C_01", ownership_status="verified_owner",
        sub_status=SubmissionStatus.APPROVED.value, submitted_at=m_2_ago,
    )
    _add_snaps(s_elig_3, SocialPlatform.INSTAGRAM.value, "DEMO_IG_C3", [
        (m_2_ago, "m2", {"views": 9600, "likes": 740, "comments": 48, "shares": 120}),
        (m_1_ago, "m1", {"views": 21400, "likes": 1620, "comments": 103, "shares": 284}),
        (m_cur_early, "mc", {"views": 29800, "likes": 2290, "comments": 142, "shares": 410}),
        (d_curr, "t1", {"views": 35600, "likes": 2740, "comments": 169, "shares": 492}),
    ])

    s_elig_4 = _add_submission(
        org=org_north, reviewer=agency_north_user, camp=camp_tt_sound, creator=creator_c,
        platform=SocialPlatform.TIKTOK.value, video_id="740000000001",
        owner_channel_id="TT_DEMO_C_01", ownership_status="verified_owner",
        sub_status=SubmissionStatus.APPROVED.value, submitted_at=m_1_ago,
    )
    _add_snaps(s_elig_4, SocialPlatform.TIKTOK.value, "740000000001", [
        (m_1_ago, "m1", {"views": 14000, "likes": 1150, "comments": 82, "shares": 195}),
        (m_cur_early, "mc", {"views": 27500, "likes": 2310, "comments": 164, "shares": 405}),
        (d_prev, "t0", {"views": 33200, "likes": 2790, "comments": 191, "shares": 488}),
        (d_curr, "t1", {"views": 38900, "likes": 3240, "comments": 224, "shares": 562}),
    ])

    s_elig_5 = _add_submission(
        org=org_alpha, reviewer=agency_alpha_user, camp=camp_yt_launch, creator=creator_d,
        platform=SocialPlatform.YOUTUBE.value, video_id="DEMO_YT_D5",
        owner_channel_id="UC_DEMO_D_YT", ownership_status="verified_owner",
        sub_status=SubmissionStatus.APPROVED.value, submitted_at=m_1_ago,
    )
    _add_snaps(s_elig_5, SocialPlatform.YOUTUBE.value, "DEMO_YT_D5", [
        (m_1_ago, "m1", {"views": 4800, "likes": 290, "comments": 21, "shares": 11}),
        (m_cur_early, "mc", {"views": 11200, "likes": 690, "comments": 49, "shares": 27}),
        (d_curr, "t1", {"views": 15900, "likes": 975, "comments": 68, "shares": 41}),
    ])

    # ---- 3 PENDING VERIFICATION submissions (diverse reasons) ----
    s_pend_owner = _add_submission(
        org=org_alpha, reviewer=agency_alpha_user, camp=camp_yt_launch, creator=creator_b,
        platform=SocialPlatform.YOUTUBE.value, video_id="DEMO_PEND_B1",
        owner_channel_id="UC_UNMATCHED_999", ownership_status="owner_mismatch",
        sub_status=SubmissionStatus.APPROVED.value, submitted_at=m_1_ago,
    )
    _add_snaps(s_pend_owner, SocialPlatform.YOUTUBE.value, "DEMO_PEND_B1", [
        (m_1_ago, "m1", {"views": 4200, "likes": 205, "comments": 14, "shares": 7}),
        (d_curr, "t1", {"views": 8600, "likes": 430, "comments": 29, "shares": 15}),
    ])

    _add_submission(
        org=org_alpha, reviewer=agency_alpha_user, camp=camp_fixed_sprint, creator=creator_a,
        platform=SocialPlatform.YOUTUBE.value, video_id="DEMO_REV_A3",
        owner_channel_id="UC_DEMO_A_YT", ownership_status="verified_owner",
        sub_status=SubmissionStatus.CHANGES_REQUESTED.value, submitted_at=m_cur_early,
    )

    _add_submission(
        org=org_north, reviewer=agency_north_user, camp=camp_ig_design, creator=creator_e,
        platform=SocialPlatform.INSTAGRAM.value, video_id="DEMO_SUB_E1",
        owner_channel_id=None, ownership_status="unchecked",
        sub_status=SubmissionStatus.SUBMITTED.value, submitted_at=d_prev,
    )

    # ---- 2 ON HOLD submissions (spike anomaly + stale snapshot) ----
    s_hold_spike = _add_submission(
        org=org_alpha, reviewer=agency_alpha_user, camp=camp_fixed_sprint, creator=creator_b,
        platform=SocialPlatform.YOUTUBE.value, video_id="DEMO_HOLD_B2",
        owner_channel_id="UC_DEMO_B_YT", ownership_status="verified_owner",
        sub_status=SubmissionStatus.APPROVED.value, submitted_at=m_1_ago,
    )
    _add_snaps(s_hold_spike, SocialPlatform.YOUTUBE.value, "DEMO_HOLD_B2", [
        (d_prev, "t0", {"views": 2000, "likes": 15, "comments": 1, "shares": 0}),
        (d_curr, "t1", {"views": 20000, "likes": 15, "comments": 1, "shares": 0}),
    ])

    s_hold_stale = _add_submission(
        org=org_north, reviewer=agency_north_user, camp=camp_tt_sound, creator=creator_b,
        platform=SocialPlatform.TIKTOK.value, video_id="740000000002",
        owner_channel_id="TT_DEMO_B_OLD", ownership_status="verified_owner",
        sub_status=SubmissionStatus.APPROVED.value, submitted_at=m_2_ago,
    )
    _add_snaps(s_hold_stale, SocialPlatform.TIKTOK.value, "740000000002", [
        (m_2_ago, "m2", {"views": 6100, "likes": 310, "comments": 18, "shares": 24}),
        (d_stale, "stale", {"views": 9400, "likes": 485, "comments": 26, "shares": 39}),
    ])

    # ---- Pending applications so Agency queues look active ----
    db.add_all(
        [
            CampaignApplication(
                campaign_id=camp_yt_launch.id,
                organization_id=org_alpha.id,
                creator_user_id=creator_e.id,
                message="Interested in producing a detailed walkthrough for your audience.",
                status=ApplicationStatus.PENDING.value,
                applied_at=d_prev,
            ),
            CampaignApplication(
                campaign_id=camp_ig_design.id,
                organization_id=org_north.id,
                creator_user_id=creator_d.id,
                message="Portfolio matches clean design workflow reels.",
                status=ApplicationStatus.PENDING.value,
                applied_at=d_curr,
            ),
            AbuseReport(
                reporter_user_id=agency_alpha_user.id,
                target_type="submission",
                target_id=str(s_hold_spike.id),
                reason="Abnormal view jump with flat likes and comments (demo review item).",
                status=AbuseReportStatus.OPEN.value,
            ),
        ]
    )

    db.commit()
    return recompute_gold_summaries(db, data_mode=AnalyticsDataMode.DEMO.value, as_of=now)


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed or wipe isolated SLASH demo_only analytics data.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--seed", action="store_true", help="Replace 4-month demo dataset and recompute demo Gold summaries")
    group.add_argument("--wipe", action="store_true", help="Delete 100% of demo_only rows and demo Gold summaries")
    args = parser.parse_args()

    session_local = get_session_factory()
    with session_local() as db:
        if args.seed:
            summary = seed_demo_dataset(db)
            print(f"Seeded 4-month demo_only dataset and recomputed Gold summaries: {summary}")
        else:
            deleted = wipe_demo_dataset(db)
            print(f"Wiped demo_only dataset: {deleted}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
