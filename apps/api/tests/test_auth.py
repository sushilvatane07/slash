from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import generate_one_time_token
from app.models.enums import AgencyVerificationStatus, UserStatus
from app.models.identity import AuthToken, User
from app.models.platform import AuditLog, OutboxEvent


def test_register_creator_honest_email_status_and_outbox(client, db_session: Session):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "CreatorOne@Example.com",
            "password": "ValidPassword123!",
            "role": "creator",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
            "policy_version": "draft-v1",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["email"] == "creatorone@example.com"
    assert body["user"]["role"] == "creator"
    assert body["user"]["email_verified"] is False
    assert body["verification_email_status"] == "unconfigured"
    assert "password" not in str(body).lower()

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "creatorone@example.com",
            "password": "ValidPassword123!",
            "role": "creator",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    assert dup.status_code == 409

    # Audit log and outbox event created in transaction without password/tokens
    audits = db_session.scalars(select(AuditLog).where(AuditLog.action == "auth.register")).all()
    assert len(audits) == 1
    outbox = db_session.scalars(
        select(OutboxEvent).where(OutboxEvent.event_type == "user.registered")
    ).all()
    assert len(outbox) == 1
    assert "password" not in str(outbox[0].payload).lower()


def test_public_registration_blocks_admin_underage_and_missing_policy(client):
    # Admin role strictly rejected
    admin_attempt = client.post(
        "/api/v1/auth/register",
        json={
            "email": "hacker@example.com",
            "password": "ValidPassword123!",
            "role": "admin",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    assert admin_attempt.status_code == 422

    # Under 18 rejected
    minor = client.post(
        "/api/v1/auth/register",
        json={
            "email": "minor@example.com",
            "password": "ValidPassword123!",
            "role": "creator",
            "confirmed_adult_18_plus": False,
            "policy_acknowledged": True,
        },
    )
    assert minor.status_code == 422

    # Missing policy acknowledgement rejected
    no_policy = client.post(
        "/api/v1/auth/register",
        json={
            "email": "nopolicy@example.com",
            "password": "ValidPassword123!",
            "role": "creator",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": False,
        },
    )
    assert no_policy.status_code == 422


def test_login_logout_disabled_account_and_email_verification(client, db_session: Session):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "verifyme@example.com",
            "password": "ValidPassword123!",
            "role": "creator",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    assert reg.status_code == 201
    user_id = reg.json()["user"]["id"]

    # Wrong password rejected
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "verifyme@example.com", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login sets cookie and returns token
    good_login = client.post(
        "/api/v1/auth/login",
        json={"email": "verifyme@example.com", "password": "ValidPassword123!"},
    )
    assert good_login.status_code == 200
    token = good_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email_verified"] is False

    # Issue known verification token directly in DB for deterministic verification test
    raw, digest = generate_one_time_token()
    db_session.add(
        AuthToken(
            user_id=user_id,
            purpose="email_verification",
            token_hash=digest,
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
    )
    db_session.commit()

    verify_res = client.post("/api/v1/auth/verify-email", json={"token": raw})
    assert verify_res.status_code == 200

    # Reusing single-use token must fail
    reuse_res = client.post("/api/v1/auth/verify-email", json={"token": raw})
    assert reuse_res.status_code == 400

    me_verified = client.get("/api/v1/auth/me", headers=headers)
    assert me_verified.json()["email_verified"] is True

    # Disabled account cannot log in or call protected routes
    user = db_session.scalar(select(User).where(User.email == "verifyme@example.com"))
    assert user is not None
    user.status = UserStatus.DISABLED.value
    db_session.commit()

    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "verifyme@example.com", "password": "ValidPassword123!"},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 403


def test_password_reset_flow_non_enumerating(client, db_session: Session):
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "reset@example.com",
            "password": "OldPassword123!",
            "role": "creator",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )

    unknown = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    known = client.post("/api/v1/auth/forgot-password", json={"email": "reset@example.com"})
    assert unknown.status_code == 200
    assert known.status_code == 200
    assert unknown.json()["message"] == known.json()["message"]

    user = db_session.scalar(select(User).where(User.email == "reset@example.com"))
    assert user is not None
    raw, digest = generate_one_time_token()
    db_session.add(
        AuthToken(
            user_id=user.id,
            purpose="password_reset",
            token_hash=digest,
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        )
    )
    db_session.commit()

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw, "new_password": "NewStrongPassword456!"},
    )
    assert reset.status_code == 200

    # Old password fails, new password succeeds, token cannot be reused
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.com", "password": "OldPassword123!"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.com", "password": "NewStrongPassword456!"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/auth/reset-password",
            json={"token": raw, "new_password": "AnotherPassword789!"},
        ).status_code
        == 400
    )


def test_admin_bootstrap_requires_secret(client, monkeypatch):
    monkeypatch.delenv("ADMIN_INVITE_BOOTSTRAP_SECRET", raising=False)
    get_settings.cache_clear()
    disabled = client.post(
        "/api/v1/auth/admin/bootstrap",
        json={
            "bootstrap_secret": "wrong",
            "email": "admin@example.com",
            "password": "AdminStrongPassword123!",
        },
    )
    assert disabled.status_code == 404

    monkeypatch.setenv("ADMIN_INVITE_BOOTSTRAP_SECRET", "invite-only-secret-xyz")
    get_settings.cache_clear()
    bad_secret = client.post(
        "/api/v1/auth/admin/bootstrap",
        json={
            "bootstrap_secret": "wrong-secret",
            "email": "admin@example.com",
            "password": "AdminStrongPassword123!",
        },
    )
    assert bad_secret.status_code == 403

    ok = client.post(
        "/api/v1/auth/admin/bootstrap",
        json={
            "bootstrap_secret": "invite-only-secret-xyz",
            "email": "admin@example.com",
            "password": "AdminStrongPassword123!",
        },
    )
    assert ok.status_code == 201
    assert ok.json()["user"]["role"] == "admin"


def test_creator_and_agency_onboarding_role_isolation(client):
    creator_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "creator@example.com",
            "password": "ValidPassword123!",
            "role": "creator",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    creator_headers = {"Authorization": f"Bearer {creator_reg.json()['access_token']}"}

    agency_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "agency@example.com",
            "password": "ValidPassword123!",
            "role": "agency",
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    agency_headers = {"Authorization": f"Bearer {agency_reg.json()['access_token']}"}

    # Creator cannot access agency onboarding endpoint
    assert (
        client.post(
            "/api/v1/organizations/onboarding",
            headers=creator_headers,
            json={
                "legal_name": "Unauthorized Org",
                "business_email": "ops@example.com",
                "contact_person": "Test",
            },
        ).status_code
        == 403
    )

    # Agency cannot access creator onboarding endpoint
    assert (
        client.post(
            "/api/v1/creators/onboarding",
            headers=agency_headers,
            json={"display_name": "Unauthorized Creator"},
        ).status_code
        == 403
    )

    # Valid creator onboarding
    c_onboard = client.post(
        "/api/v1/creators/onboarding",
        headers=creator_headers,
        json={
            "display_name": "Alex Creator",
            "bio": "Technology reviews",
            "country_code": "in",
            "niches": ["Tech", "tech", "Gadgets"],
        },
    )
    assert c_onboard.status_code == 200
    assert c_onboard.json()["country_code"] == "IN"
    assert c_onboard.json()["niches"] == ["tech", "gadgets"]

    # Valid agency onboarding starts strictly as pending
    a_onboard = client.post(
        "/api/v1/organizations/onboarding",
        headers=agency_headers,
        json={
            "legal_name": "North Media Pvt Ltd",
            "website": "https://example.com",
            "business_email": "hello@example.com",
            "contact_person": "Manager Name",
            "description": "Campaign agency",
        },
    )
    assert a_onboard.status_code == 200
    assert a_onboard.json()["verification_status"] == AgencyVerificationStatus.PENDING.value
