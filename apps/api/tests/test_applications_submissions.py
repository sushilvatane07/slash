from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.campaigns import CampaignMember
from app.models.enums import SocialPlatform
from app.models.platform import Notification, OutboxEvent
from app.services.url_validator import validate_and_normalize_video_url


def _setup_verified_agency_and_campaign(client, monkeypatch, max_slots: int = 1):
    monkeypatch.setenv("ADMIN_INVITE_BOOTSTRAP_SECRET", "test-secret-phase45")
    get_settings.cache_clear()
    admin_res = client.post(
        "/api/v1/auth/admin/bootstrap",
        json={
            "bootstrap_secret": "test-secret-phase45",
            "email": "admin45@example.com",
            "password": "AdminStrongPassword123!",
        },
    )
    admin_h = {"Authorization": f"Bearer {admin_res.json()['access_token']}"}

    a1 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "agency1@example.com",
            "password": "StrongPassword123!",
            "role": "agency",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    a1_h = {"Authorization": f"Bearer {a1.json()['access_token']}"}
    org1 = client.post(
        "/api/v1/organizations/onboarding",
        headers=a1_h,
        json={"legal_name": "Agency One", "business_email": "a1@example.com", "contact_person": "One"},
    )
    client.post(
        f"/api/v1/admin/agencies/{org1.json()['id']}/decision",
        headers=admin_h,
        json={"status": "verified"},
    )

    now = datetime.now(UTC)
    camp = client.post(
        "/api/v1/agency/campaigns",
        headers=a1_h,
        json={
            "title": "Launch Video Campaign",
            "description": "Create and publish one product walkthrough video following guidelines.",
            "objective": "Awareness",
            "platform": "multi",
            "content_type": "video",
            "target_audience": "Adults",
            "category": "tech",
            "required_deliverables": "One published video URL",
            "creator_eligibility": "18+",
            "content_guidelines": "Clear sponsorship disclosure required.",
            "compensation_type": "unpaid",
            "max_creator_slots": max_slots,
            "applications_open_at": now.isoformat(),
            "application_deadline": (now + timedelta(days=5)).isoformat(),
            "campaign_start_at": (now + timedelta(days=6)).isoformat(),
            "campaign_end_at": (now + timedelta(days=20)).isoformat(),
            "submission_deadline": (now + timedelta(days=21)).isoformat(),
        },
    )
    camp_id = camp.json()["id"]
    client.post(
        f"/api/v1/agency/campaigns/{camp_id}/transition",
        headers=a1_h,
        json={"status": "published"},
    )
    return a1_h, camp_id


def _register_creator(client, email: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "role": "creator",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_url_validator_normalization_and_ssrf_protection():
    yt = validate_and_normalize_video_url("https://youtu.be/dQw4w9WgXcQ?t=12")
    assert yt.platform == SocialPlatform.YOUTUBE
    assert yt.platform_video_id == "dQw4w9WgXcQ"
    assert yt.normalized_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    yt_shorts = validate_and_normalize_video_url("https://www.youtube.com/shorts/abcDEF12345")
    assert yt_shorts.platform == SocialPlatform.YOUTUBE
    assert yt_shorts.normalized_url == "https://www.youtube.com/shorts/abcDEF12345"

    ig = validate_and_normalize_video_url("https://instagram.com/reels/C12345abcDE/?igsh=xyz")
    assert ig.platform == SocialPlatform.INSTAGRAM
    assert ig.platform_video_id == "C12345abcDE"
    assert ig.normalized_url == "https://www.instagram.com/reel/C12345abcDE/"

    tt = validate_and_normalize_video_url("https://www.tiktok.com/@creator.name/video/7301234567890123456")
    assert tt.platform == SocialPlatform.TIKTOK
    assert tt.platform_video_id == "7301234567890123456"

    bad_urls = [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "http://127.0.0.1:8000/watch?v=dQw4w9WgXcQ",
        "http://169.254.169.254/latest/meta-data/",
        "https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ",
        "https://user:pass@www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com:8443/watch?v=dQw4w9WgXcQ",
        "https://example.com/some-video",
    ]
    for bad in bad_urls:
        with pytest.raises(AppError):
            validate_and_normalize_video_url(bad)


def test_full_application_participation_and_versioned_submission_workflow(
    client, db_session: Session, monkeypatch
):
    a1_h, camp_id = _setup_verified_agency_and_campaign(client, monkeypatch, max_slots=1)
    c1_h = _register_creator(client, "c1@example.com")
    c2_h = _register_creator(client, "c2@example.com")

    # Second agency for cross-tenant tests
    a2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "agency2@example.com",
            "password": "StrongPassword123!",
            "role": "agency",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    a2_h = {"Authorization": f"Bearer {a2.json()['access_token']}"}
    client.post(
        "/api/v1/organizations/onboarding",
        headers=a2_h,
        json={"legal_name": "Agency Two", "business_email": "a2@example.com", "contact_person": "Two"},
    )

    # Creator 1 applies
    app1 = client.post(
        f"/api/v1/campaigns/{camp_id}/applications",
        headers=c1_h,
        json={"message": "I create concise technology review videos."},
    )
    assert app1.status_code == 201
    app1_id = app1.json()["id"]

    # Duplicate application prevented
    assert (
        client.post(
            f"/api/v1/campaigns/{camp_id}/applications",
            headers=c1_h,
            json={"message": "Duplicate application attempt."},
        ).status_code
        == 409
    )

    # Creator 2 applies, agency rejects -> NO campaign_members record created
    app2 = client.post(
        f"/api/v1/campaigns/{camp_id}/applications",
        headers=c2_h,
        json={"message": "Interested in participating in this campaign."},
    )
    app2_id = app2.json()["id"]
    assert (
        client.post(
            f"/api/v1/agency/applications/{app2_id}/decision",
            headers=a1_h,
            json={"decision": "rejected"},
        ).status_code
        == 422
    )
    rej = client.post(
        f"/api/v1/agency/applications/{app2_id}/decision",
        headers=a1_h,
        json={"decision": "rejected", "decision_comment": "Audience mismatch."},
    )
    assert rej.status_code == 200
    assert db_session.scalars(select(CampaignMember)).all() == []

    # Cross-tenant agency cannot access or decide app1
    assert client.get(f"/api/v1/agency/applications/{app1_id}", headers=a2_h).status_code == 403
    assert (
        client.post(
            f"/api/v1/agency/applications/{app1_id}/decision",
            headers=a2_h,
            json={"decision": "accepted"},
        ).status_code
        == 403
    )

    # Agency 1 accepts creator 1 -> creates CampaignMember transactionally
    acc = client.post(
        f"/api/v1/agency/applications/{app1_id}/decision",
        headers=a1_h,
        json={"decision": "accepted", "decision_comment": "Welcome aboard."},
    )
    assert acc.status_code == 200
    active_list = client.get("/api/v1/creator/active-campaigns", headers=c1_h).json()
    assert len(active_list) == 1
    member_id = active_list[0]["id"]

    # Non-accepted creator 2 cannot submit using creator 1's participation
    assert (
        client.post(
            "/api/v1/creator/submissions",
            headers=c2_h,
            json={
                "campaign_member_id": member_id,
                "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            },
        ).status_code
        == 403
    )

    # Malicious URL blocked
    assert (
        client.post(
            "/api/v1/creator/submissions",
            headers=c1_h,
            json={"campaign_member_id": member_id, "video_url": "http://169.254.169.254/metadata"},
        ).status_code
        == 400
    )

    # Creator 1 submits v1 YouTube URL
    sub = client.post(
        "/api/v1/creator/submissions",
        headers=c1_h,
        json={
            "campaign_member_id": member_id,
            "video_url": "https://youtu.be/dQw4w9WgXcQ",
            "notes": "Initial published video",
        },
    )
    assert sub.status_code == 201
    sub_id = sub.json()["id"]
    assert sub.json()["current_version_number"] == 1
    assert sub.json()["status"] == "submitted"
    assert sub.json()["versions"][0]["normalized_url"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    # Cross-tenant agency cannot review submission
    assert (
        client.post(
            f"/api/v1/agency/submissions/{sub_id}/review",
            headers=a2_h,
            json={"decision": "approved"},
        ).status_code
        == 403
    )

    # Agency requests revision (comment required)
    assert (
        client.post(
            f"/api/v1/agency/submissions/{sub_id}/review",
            headers=a1_h,
            json={"decision": "changes_requested"},
        ).status_code
        == 422
    )
    rev_req = client.post(
        f"/api/v1/agency/submissions/{sub_id}/review",
        headers=a1_h,
        json={"decision": "changes_requested", "comment": "Add required hashtag in description."},
    )
    assert rev_req.status_code == 200
    assert rev_req.json()["status"] == "changes_requested"

    # Creator resubmits v2 -> v1 preserved immutably
    resub = client.post(
        f"/api/v1/creator/submissions/{sub_id}/resubmit",
        headers=c1_h,
        json={
            "video_url": "https://www.youtube.com/watch?v=abcDEF12345",
            "notes": "Updated with hashtag disclosure.",
        },
    )
    assert resub.status_code == 200
    assert resub.json()["current_version_number"] == 2
    assert len(resub.json()["versions"]) == 2
    assert resub.json()["status"] == "submitted"

    # Agency approves v2 -> both review history records preserved
    approved = client.post(
        f"/api/v1/agency/submissions/{sub_id}/review",
        headers=a1_h,
        json={"decision": "approved", "comment": "Approved."},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert len(approved.json()["reviews"]) == 2

    # Notifications and outbox events exist
    assert len(db_session.scalars(select(Notification)).all()) >= 5
    assert (
        db_session.scalar(
            select(OutboxEvent).where(OutboxEvent.event_type == "submission.approved")
        )
        is not None
    )
