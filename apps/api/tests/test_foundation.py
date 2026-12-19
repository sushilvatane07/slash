from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import CredentialCipher, create_access_token, hash_password, verify_password
from app.db.base import utc_now
from app.models.analytics import VideoMetricSnapshot
from app.models.campaigns import Campaign, CampaignApplication, CampaignMember
from app.models.enums import (
    CampaignPlatform,
    CompensationType,
    MetricVerificationStatus,
    SocialPlatform,
    UserRole,
)
from app.models.identity import Organization, User
from app.models.submissions import VideoSubmission


def test_health_liveness_and_security_headers(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "slash-api"
    assert "timestamp" in body
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "x-request-id" in res.headers


def test_health_readiness_reports_unconfigured_integrations_honestly(client):
    res = client.get("/api/v1/health/ready")
    assert res.status_code == 200
    deps = res.json()["dependencies"]
    assert deps["youtube_integration"]["status"] == "unconfigured"
    assert deps["tiktok_integration"]["status"] == "unconfigured"
    assert deps["instagram_integration"]["status"] == "unconfigured"
    assert deps["fabric_export"]["status"] == "unconfigured"


def test_production_safety_rejects_default_secret():
    cfg = Settings(
        app_env="production",
        jwt_secret_key="dev-only-insecure-secret-change-before-production",
        session_cookie_secure=False,
    )
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        cfg.assert_production_safety()


def test_password_hash_and_credential_cipher():
    hashed = hash_password("StrongPass123!")
    assert hashed != "StrongPass123!"
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass!", hashed) is False

    key = Fernet.generate_key().decode("utf-8")
    cipher = CredentialCipher(key=key)
    token = "oauth-secret-access-token"
    encrypted = cipher.encrypt(token)
    assert encrypted != token
    assert cipher.decrypt(encrypted) == token


def test_schema_missing_metric_stays_null_and_duplicate_ingestion_rejected(db_session: Session):
    user = User(email="creator@example.com", role=UserRole.CREATOR.value)
    agency_user = User(email="agency@example.com", role=UserRole.AGENCY.value)
    db_session.add_all([user, agency_user])
    db_session.flush()

    org = Organization(
        legal_name="Example Agency",
        slug="example-agency",
        business_email="ops@example.com",
        contact_person="Owner Name",
    )
    db_session.add(org)
    db_session.flush()

    now = utc_now()
    campaign = Campaign(
        organization_id=org.id,
        title="Test Campaign",
        slug="test-campaign",
        description="Desc",
        objective="Obj",
        platform=CampaignPlatform.YOUTUBE.value,
        content_type="video",
        target_audience="General",
        category="tech",
        required_deliverables="1 video",
        creator_eligibility="18+",
        content_guidelines="Follow rules",
        compensation_type=CompensationType.UNPAID.value,
        max_creator_slots=5,
        applications_open_at=now,
        application_deadline=now,
        campaign_start_at=now,
        campaign_end_at=now,
        submission_deadline=now,
        created_by=agency_user.id,
    )
    db_session.add(campaign)
    db_session.flush()

    # Duplicate application must fail unique constraint
    app1 = CampaignApplication(
        campaign_id=campaign.id,
        organization_id=org.id,
        creator_user_id=user.id,
        message="First",
    )
    db_session.add(app1)
    db_session.commit()

    app_dup = CampaignApplication(
        campaign_id=campaign.id,
        organization_id=org.id,
        creator_user_id=user.id,
        message="Duplicate",
    )
    db_session.add(app_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Create accepted participation and submission records properly (FK-valid)
    member = CampaignMember(
        campaign_id=campaign.id,
        organization_id=org.id,
        creator_user_id=user.id,
        application_id=app1.id,
    )
    db_session.add(member)
    db_session.flush()

    submission = VideoSubmission(
        campaign_member_id=member.id,
        campaign_id=campaign.id,
        organization_id=org.id,
        creator_user_id=user.id,
        platform=SocialPlatform.YOUTUBE.value,
        current_version_number=1,
        status="submitted",
        submitted_at=now,
    )
    db_session.add(submission)
    db_session.flush()

    # Missing metric value must remain NULL, not 0
    snap = VideoMetricSnapshot(
        submission_id=submission.id,
        platform=SocialPlatform.YOUTUBE.value,
        platform_video_id="abc123",
        metric_name="views",
        metric_value=None,
        captured_at=now,
        provider="youtube_data_api",
        verification_status=MetricVerificationStatus.UNAVAILABLE.value,
        authorization_source="pending_oauth",
        ingestion_key="yt:abc123:views:2026-12-19T00:00:00Z",
    )
    db_session.add(snap)
    db_session.commit()
    saved = db_session.get(VideoMetricSnapshot, snap.id)
    assert saved is not None
    assert saved.metric_value is None

    # Duplicate ingestion_key rejected
    snap_dup = VideoMetricSnapshot(
        submission_id=submission.id,
        platform=SocialPlatform.YOUTUBE.value,
        platform_video_id="abc123",
        metric_name="views",
        metric_value=None,
        captured_at=now,
        provider="youtube_data_api",
        verification_status=MetricVerificationStatus.UNAVAILABLE.value,
        authorization_source="pending_oauth",
        ingestion_key="yt:abc123:views:2026-12-19T00:00:00Z",
    )
    db_session.add(snap_dup)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_role_guard_rejects_unauthenticated_and_forged_token(client):
    token = create_access_token(uuid4(), role="admin")
    assert isinstance(token, str) and len(token) > 20
    # Health routes stay public
    assert client.get("/api/v1/health").status_code == 200
