from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.platform import Notification, OutboxEvent


def _register_and_headers(client, email: str, role: str) -> tuple[str, dict[str, str]]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "role": role,
            "confirmed_adult_18_plus": True,
            "policy_acknowledged": True,
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    return res.json()["user"]["id"], {"Authorization": f"Bearer {token}"}


def _bootstrap_admin_headers(client, monkeypatch) -> dict[str, str]:
    monkeypatch.setenv("ADMIN_INVITE_BOOTSTRAP_SECRET", "test-bootstrap-secret-123")
    get_settings.cache_clear()
    res = client.post(
        "/api/v1/auth/admin/bootstrap",
        json={
            "bootstrap_secret": "test-bootstrap-secret-123",
            "email": "admin@example.com",
            "password": "AdminStrongPassword123!",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _sample_campaign_payload(**overrides) -> dict:
    now = datetime.now(UTC)
    data = {
        "title": "YouTube Product Review Campaign",
        "description": "Publish one honest review video describing key product specifications and usage.",
        "objective": "Awareness",
        "platform": "youtube",
        "content_type": "video",
        "target_audience": "Adult technology viewers",
        "category": "Technology",
        "required_deliverables": "One published YouTube video URL",
        "creator_eligibility": "Creators aged 18+ with relevant audience",
        "required_hashtags": ["#review"],
        "required_mentions": ["@brand"],
        "content_guidelines": "Disclose sponsorship clearly and follow platform rules.",
        "compensation_type": "fixed",
        "compensation_amount": "500.00",
        "currency": "usd",
        "compensation_details": "Handled outside SLASH in version 1.",
        "max_creator_slots": 5,
        "applications_open_at": now.isoformat(),
        "application_deadline": (now + timedelta(days=7)).isoformat(),
        "campaign_start_at": (now + timedelta(days=8)).isoformat(),
        "campaign_end_at": (now + timedelta(days=20)).isoformat(),
        "submission_deadline": (now + timedelta(days=21)).isoformat(),
    }
    data.update(overrides)
    return data


def test_unverified_agency_cannot_publish_and_admin_verification_workflow(
    client, db_session: Session, monkeypatch
):
    _creator_id, creator_headers = _register_and_headers(client, "creator@example.com", "creator")
    _agency_id, agency_headers = _register_and_headers(client, "agency@example.com", "agency")
    admin_headers = _bootstrap_admin_headers(client, monkeypatch)

    org_res = client.post(
        "/api/v1/organizations/onboarding",
        headers=agency_headers,
        json={
            "legal_name": "Alpha Agency",
            "business_email": "ops@alpha.example.com",
            "contact_person": "Lead Ops",
        },
    )
    assert org_res.status_code == 200
    org_id = org_res.json()["id"]
    assert org_res.json()["verification_status"] == "pending"

    # Agency creates draft campaign
    draft = client.post(
        "/api/v1/agency/campaigns",
        headers=agency_headers,
        json=_sample_campaign_payload(),
    )
    assert draft.status_code == 201
    campaign_id = draft.json()["id"]
    slug = draft.json()["slug"]
    assert draft.json()["status"] == "draft"
    assert draft.json()["category"] == "technology"
    assert draft.json()["currency"] == "USD"
    assert draft.json()["payments_processed_by_slash"] is False

    # Unverified agency cannot publish
    pub_blocked = client.post(
        f"/api/v1/agency/campaigns/{campaign_id}/transition",
        headers=agency_headers,
        json={"status": "published"},
    )
    assert pub_blocked.status_code == 403
    assert pub_blocked.json()["error"]["code"] == "agency_not_verified"

    # Non-admin cannot verify agency
    assert (
        client.post(
            f"/api/v1/admin/agencies/{org_id}/decision",
            headers=creator_headers,
            json={"status": "verified"},
        ).status_code
        == 403
    )

    # Rejection requires comment
    assert (
        client.post(
            f"/api/v1/admin/agencies/{org_id}/decision",
            headers=admin_headers,
            json={"status": "rejected"},
        ).status_code
        == 422
    )

    # Admin verifies agency -> notification & outbox created
    verify_res = client.post(
        f"/api/v1/admin/agencies/{org_id}/decision",
        headers=admin_headers,
        json={"status": "verified", "comment": "Business details verified."},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["verification_status"] == "verified"

    notifications = db_session.scalars(select(Notification)).all()
    assert len(notifications) == 1
    assert notifications[0].event_type == "agency.verification_result"

    # Draft still hidden publicly before publish
    assert client.get(f"/api/v1/campaigns/{slug}").status_code == 404

    # Now verified agency can publish
    pub_ok = client.post(
        f"/api/v1/agency/campaigns/{campaign_id}/transition",
        headers=agency_headers,
        json={"status": "published"},
    )
    assert pub_ok.status_code == 200
    assert pub_ok.json()["status"] == "published"

    # Public discovery & detail now return the campaign
    listing = client.get("/api/v1/campaigns?platform=youtube&q=Review&category=technology")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["slug"] == slug

    detail = client.get(f"/api/v1/campaigns/{slug}")
    assert detail.status_code == 200
    assert detail.json()["payments_processed_by_slash"] is False

    # Lifecycle: published -> paused -> active -> completed -> archived
    for next_status in ("paused", "active", "completed", "archived"):
        tr = client.post(
            f"/api/v1/agency/campaigns/{campaign_id}/transition",
            headers=agency_headers,
            json={"status": next_status},
        )
        assert tr.status_code == 200
        assert tr.json()["status"] == next_status

    # Archived campaign cannot be edited
    edit_archived = client.patch(
        f"/api/v1/agency/campaigns/{campaign_id}",
        headers=agency_headers,
        json={"title": "Should Fail"},
    )
    assert edit_archived.status_code == 409

    # Outbox recorded campaign.published event
    published_events = db_session.scalars(
        select(OutboxEvent).where(OutboxEvent.event_type == "campaign.published")
    ).all()
    assert len(published_events) == 1


def test_cross_tenant_campaign_isolation_and_validation(client):
    _a1, h1 = _register_and_headers(client, "a1@example.com", "agency")
    _a2, h2 = _register_and_headers(client, "a2@example.com", "agency")

    client.post(
        "/api/v1/organizations/onboarding",
        headers=h1,
        json={"legal_name": "Agency One", "business_email": "one@example.com", "contact_person": "One"},
    )
    client.post(
        "/api/v1/organizations/onboarding",
        headers=h2,
        json={"legal_name": "Agency Two", "business_email": "two@example.com", "contact_person": "Two"},
    )

    c1 = client.post("/api/v1/agency/campaigns", headers=h1, json=_sample_campaign_payload())
    assert c1.status_code == 201
    c1_id = c1.json()["id"]

    # Agency Two cannot read, edit, or transition Agency One's campaign
    assert client.get(f"/api/v1/agency/campaigns/{c1_id}", headers=h2).status_code == 403
    assert (
        client.patch(
            f"/api/v1/agency/campaigns/{c1_id}",
            headers=h2,
            json={"title": "Hijacked Title"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/agency/campaigns/{c1_id}/transition",
            headers=h2,
            json={"status": "archived"},
        ).status_code
        == 403
    )

    # Agency Two list returns 0
    assert client.get("/api/v1/agency/campaigns", headers=h2).json()["total"] == 0

    # Invalid fixed compensation without currency rejected
    bad_comp = client.post(
        "/api/v1/agency/campaigns",
        headers=h1,
        json=_sample_campaign_payload(compensation_type="fixed", currency=None),
    )
    assert bad_comp.status_code == 422

    # Invalid date window rejected
    now = datetime.now(UTC)
    bad_dates = client.post(
        "/api/v1/agency/campaigns",
        headers=h1,
        json=_sample_campaign_payload(
            applications_open_at=(now + timedelta(days=10)).isoformat(),
            application_deadline=(now + timedelta(days=2)).isoformat(),
        ),
    )
    assert bad_dates.status_code == 422
