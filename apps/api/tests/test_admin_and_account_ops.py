from app.core.config import get_settings
from tests.test_applications_submissions import (
    _register_creator,
    _setup_verified_agency_and_campaign,
)


def _admin_headers(client, monkeypatch) -> dict[str, str]:
    monkeypatch.setenv("ADMIN_INVITE_BOOTSTRAP_SECRET", "ops-secret-123")
    get_settings.cache_clear()
    res = client.post(
        "/api/v1/auth/admin/bootstrap",
        json={
            "bootstrap_secret": "ops-secret-123",
            "email": "admin-ops@example.com",
            "password": "AdminStrongPassword123!",
        },
    )
    if res.status_code == 201:
        return {"Authorization": f"Bearer {res.json()['access_token']}"}
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin-ops@example.com", "password": "AdminStrongPassword123!"},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_social_accounts_honest_status_and_ownership(client):
    c1 = _register_creator(client, "sa1@example.com")
    c2 = _register_creator(client, "sa2@example.com")

    created = client.post(
        "/api/v1/creator/social-accounts",
        headers=c1,
        json={
            "platform": "youtube",
            "platform_account_id": "UC1234567890",
            "handle": "@creator1",
            "channel_url": "https://www.youtube.com/@creator1",
        },
    )
    assert created.status_code == 201
    # Without approved OAuth integration, never claims "connected"
    assert created.json()["authorization_status"] == "unavailable"
    acc_id = created.json()["id"]

    # Another creator cannot delete it
    assert client.delete(f"/api/v1/creator/social-accounts/{acc_id}", headers=c2).status_code == 403
    assert client.delete(f"/api/v1/creator/social-accounts/{acc_id}", headers=c1).status_code == 200


def test_change_password_and_data_requests(client, monkeypatch):
    c1 = _register_creator(client, "pwchange@example.com")
    admin_h = _admin_headers(client, monkeypatch)

    assert (
        client.post(
            "/api/v1/auth/change-password",
            headers=c1,
            json={"current_password": "WrongPassword!", "new_password": "BrandNewPassword123!"},
        ).status_code
        == 401
    )
    ok = client.post(
        "/api/v1/auth/change-password",
        headers=c1,
        json={"current_password": "StrongPassword123!", "new_password": "BrandNewPassword123!"},
    )
    assert ok.status_code == 200

    # Access request submitted & visible to admin
    dr = client.post(
        "/api/v1/data-requests",
        headers=c1,
        json={"request_type": "access", "notes": "Export my profile data."},
    )
    assert dr.status_code == 201
    req_id = dr.json()["id"]
    assert client.get("/api/v1/admin/data-requests", headers=c1).status_code == 403
    assert len(client.get("/api/v1/admin/data-requests", headers=admin_h).json()) == 1
    assert (
        client.post(
            f"/api/v1/admin/data-requests/{req_id}/handle",
            headers=admin_h,
            json={"status": "completed", "notes": "Provided export."},
        ).status_code
        == 200
    )


def test_admin_moderation_reports_users_analytics_and_system_health(client, monkeypatch):
    a1_h, camp_id = _setup_verified_agency_and_campaign(client, monkeypatch, max_slots=3)
    c1 = _register_creator(client, "reporter@example.com")
    admin_h = client.post(
        "/api/v1/auth/login",
        json={"email": "admin45@example.com", "password": "AdminStrongPassword123!"},
    )
    admin_headers = {"Authorization": f"Bearer {admin_h.json()['access_token']}"}

    # Agency analytics returns campaign row with honest null views
    analytics = client.get("/api/v1/agency/analytics", headers=a1_h)
    assert analytics.status_code == 200
    assert len(analytics.json()["campaigns"]) == 1
    assert analytics.json()["campaigns"][0]["current_approved_views"] is None
    assert analytics.json()["campaigns"][0]["views_status"] == "unavailable"

    # Non-admin denied on admin endpoints
    assert client.get("/api/v1/admin/users", headers=c1).status_code == 403
    assert client.get("/api/v1/admin/campaigns", headers=c1).status_code == 403
    assert client.get("/api/v1/admin/system-health", headers=c1).status_code == 403

    # Abuse report lifecycle
    rep = client.post(
        "/api/v1/reports",
        headers=c1,
        json={"target_type": "campaign", "target_id": camp_id, "reason": "Suspected policy violation."},
    )
    assert rep.status_code == 201
    rep_id = rep.json()["id"]
    assert (
        client.post(
            f"/api/v1/admin/reports/{rep_id}/resolve",
            headers=admin_headers,
            json={"status": "resolved", "resolution_note": "Reviewed and handled."},
        ).status_code
        == 200
    )

    # Campaign moderation
    mod = client.post(
        f"/api/v1/admin/campaigns/{camp_id}/moderate",
        headers=admin_headers,
        json={"status": "paused", "reason": "Pending compliance check."},
    )
    assert mod.status_code == 200
    assert mod.json()["status"] == "paused"

    # System health reports launch gates without secrets
    health = client.get("/api/v1/admin/system-health", headers=admin_headers)
    assert health.status_code == 200
    body = health.json()
    assert body["database"]["status"] == "ok"
    assert "launch_gates" in body
    assert "jwt_secret_key" not in str(body).lower()
