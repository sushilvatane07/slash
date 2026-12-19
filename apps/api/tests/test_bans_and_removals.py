from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from tests.test_applications_submissions import (
    _register_creator,
    _setup_verified_agency_and_campaign,
)


def _create_second_verified_agency_and_campaign(client, admin_headers: dict[str, str]):
    a2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "agency_b@example.com",
            "password": "StrongPassword123!",
            "role": "agency",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    a2_h = {"Authorization": f"Bearer {a2.json()['access_token']}"}
    org2 = client.post(
        "/api/v1/organizations/onboarding",
        headers=a2_h,
        json={"legal_name": "Agency B", "business_email": "b@example.com", "contact_person": "Owner B"},
    )
    client.post(
        f"/api/v1/admin/agencies/{org2.json()['id']}/decision",
        headers=admin_headers,
        json={"status": "verified"},
    )
    now = datetime.now(UTC)
    c2 = client.post(
        "/api/v1/agency/campaigns",
        headers=a2_h,
        json={
            "title": "Agency B Campaign",
            "description": "Independent campaign owned by Agency B for cross-tenant testing.",
            "objective": "Awareness",
            "platform": "youtube",
            "content_type": "video",
            "target_audience": "Adults",
            "category": "tech",
            "required_deliverables": "1 video URL",
            "creator_eligibility": "18+",
            "content_guidelines": "Disclose clearly.",
            "compensation_type": "unpaid",
            "max_creator_slots": 5,
            "applications_open_at": now.isoformat(),
            "application_deadline": (now + timedelta(days=5)).isoformat(),
            "campaign_start_at": (now + timedelta(days=6)).isoformat(),
            "campaign_end_at": (now + timedelta(days=20)).isoformat(),
            "submission_deadline": (now + timedelta(days=21)).isoformat(),
        },
    )
    c2_id = c2.json()["id"]
    client.post(
        f"/api/v1/agency/campaigns/{c2_id}/transition",
        headers=a2_h,
        json={"status": "published"},
    )
    return a2_h, org2.json()["id"], c2_id


def test_agency_ban_creator_is_tenant_scoped_only(client, monkeypatch):
    a1_h, c1_id = _setup_verified_agency_and_campaign(client, monkeypatch, max_slots=3)
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin45@example.com", "password": "AdminStrongPassword123!"},
    )
    admin_h = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    a2_h, _org2_id, c2_id = _create_second_verified_agency_and_campaign(client, admin_h)

    creator_h = _register_creator(client, "multi_creator@example.com")
    creator_id = client.get("/api/v1/auth/me", headers=creator_h).json()["id"]

    # Creator applies to Agency A and is accepted
    app_a = client.post(
        f"/api/v1/campaigns/{c1_id}/applications",
        headers=creator_h,
        json={"message": "Applying to Agency A campaign."},
    )
    assert app_a.status_code == 201
    client.post(
        f"/api/v1/agency/applications/{app_a.json()['id']}/decision",
        headers=a1_h,
        json={"decision": "accepted"},
    )
    member_id = client.get("/api/v1/agency/participants", headers=a1_h).json()[0]["id"]

    # Cross-tenant: Agency B cannot remove Agency A's participant
    assert client.delete(f"/api/v1/agency/participants/{member_id}", headers=a2_h).status_code == 403

    # Agency A bans creator -> removes participation inside Agency A only
    ban_res = client.post(
        f"/api/v1/agency/creators/{creator_id}/ban",
        headers=a1_h,
        json={"reason": "Repeated policy violation on our campaign."},
    )
    assert ban_res.status_code == 201
    assert ban_res.json()["participations_removed"] == 1

    # Creator cannot apply to Agency A again
    blocked_a = client.post(
        f"/api/v1/campaigns/{c1_id}/applications",
        headers=creator_h,
        json={"message": "Trying again after ban."},
    )
    assert blocked_a.status_code == 403
    assert blocked_a.json()["error"]["code"] == "creator_banned_by_agency"

    # Creator CAN STILL apply to Agency B freely!
    ok_b = client.post(
        f"/api/v1/campaigns/{c2_id}/applications",
        headers=creator_h,
        json={"message": "Applying to Agency B campaign unaffected by Agency A ban."},
    )
    assert ok_b.status_code == 201

    # Unban by Agency A works
    assert client.delete(f"/api/v1/agency/creators/{creator_id}/ban", headers=a1_h).status_code == 200


def test_admin_ban_and_permanently_remove_agency(client, monkeypatch):
    a1_h, _c1_id = _setup_verified_agency_and_campaign(client, monkeypatch, max_slots=2)
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin45@example.com", "password": "AdminStrongPassword123!"},
    )
    admin_h = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    org_id = client.get("/api/v1/organizations/me", headers=a1_h).json()["id"]

    creator_h = _register_creator(client, "nonadmin@example.com")
    # Non-admin denied ban/remove
    assert (
        client.post(
            f"/api/v1/admin/agencies/{org_id}/ban",
            headers=creator_h,
            json={"reason": "Unauthorized ban attempt."},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/admin/agencies/{org_id}", headers=creator_h).status_code == 403

    # Admin bans agency -> suspends org, pauses campaign, disables member user
    ban = client.post(
        f"/api/v1/admin/agencies/{org_id}/ban",
        headers=admin_h,
        json={"reason": "Terms violation.", "disable_member_accounts": True},
    )
    assert ban.status_code == 200
    assert ban.json()["verification_status"] == "suspended"
    assert ban.json()["campaigns_paused"] == 1
    assert ban.json()["members_disabled"] == 1

    # Disabled agency member can no longer access API
    assert client.get("/api/v1/auth/me", headers=a1_h).status_code == 403

    # Admin permanently removes agency and its child records cleanly
    rem = client.delete(f"/api/v1/admin/agencies/{org_id}?reason=Removed+after+ban", headers=admin_h)
    assert rem.status_code == 200
    assert rem.json()["deleted"] is True
    assert client.get(f"/api/v1/admin/agencies/{org_id}", headers=admin_h).status_code == 404
    assert get_settings() is not None
