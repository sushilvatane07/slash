from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.integrations.email import send_transactional_email
from app.integrations.fabric.exporter import build_fabric_envelope, dispatch_pending_outbox_events
from app.integrations.social.adapters import InstagramAdapter, TikTokAdapter, YouTubeAdapter
from app.integrations.social.base import MetricObservationInput
from app.models.enums import MetricVerificationStatus, SocialPlatform
from app.models.platform import OutboxEvent
from app.services.growth_engine import (
    calculate_engagement_rate,
    calculate_growth_percentage,
    compute_and_store_growth_index,
    ingest_metric_snapshot,
)
from tests.test_applications_submissions import (
    _register_creator,
    _setup_verified_agency_and_campaign,
)


def test_growth_formulas_and_missing_value_honesty():
    assert calculate_growth_percentage(150, 100) == 50.0
    assert calculate_growth_percentage(80, 100) == -20.0
    assert calculate_growth_percentage(100, 0) is None
    assert calculate_growth_percentage(None, 100) is None
    assert calculate_growth_percentage(100, None) is None

    assert calculate_engagement_rate(views=1000, likes=50, comments=10, shares=None) == 6.0
    assert calculate_engagement_rate(views=0, likes=50) is None
    assert calculate_engagement_rate(views=None, likes=50) is None
    assert calculate_engagement_rate(views=1000, likes=None, comments=None, shares=None) is None


def test_social_adapters_and_email_are_honest_when_unconfigured():
    assert YouTubeAdapter().is_configured() is False
    assert YouTubeAdapter().fetch_video_metrics(platform_video_id="dQw4w9WgXcQ").ok is False
    assert TikTokAdapter().fetch_video_metrics(platform_video_id="1234567890").status == "pending_approval"
    assert (
        InstagramAdapter().fetch_video_metrics(platform_video_id="C12345abcDE").status
        == "pending_approval"
    )

    email_res = send_transactional_email(to_email="u@example.com", subject="Hi", body_text="Test")
    assert email_res.delivered is False
    assert email_res.status == "unconfigured"

    assert YouTubeAdapter().platform == SocialPlatform.YOUTUBE


def test_dashboard_latest_snapshot_only_idempotent_ingestion_and_growth_index(
    client, db_session: Session, monkeypatch
):
    a1_h, camp_id = _setup_verified_agency_and_campaign(client, monkeypatch, max_slots=2)
    c1_h = _register_creator(client, "creator_dash@example.com")
    c2_h = _register_creator(client, "creator_other@example.com")

    # Apply, accept, submit, approve
    app1 = client.post(
        f"/api/v1/campaigns/{camp_id}/applications",
        headers=c1_h,
        json={"message": "Ready to participate and submit video."},
    )
    client.post(
        f"/api/v1/agency/applications/{app1.json()['id']}/decision",
        headers=a1_h,
        json={"decision": "accepted"},
    )
    member_id = client.get("/api/v1/creator/active-campaigns", headers=c1_h).json()[0]["id"]
    sub = client.post(
        "/api/v1/creator/submissions",
        headers=c1_h,
        json={
            "campaign_member_id": member_id,
            "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        },
    )
    sub_id = sub.json()["id"]
    client.post(
        f"/api/v1/agency/submissions/{sub_id}/review",
        headers=a1_h,
        json={"decision": "approved"},
    )

    # Before any metric snapshot: views metric MUST be None (unavailable), not 0
    agency_dash_empty = client.get("/api/v1/agency/dashboard", headers=a1_h).json()
    views_metric_empty = next(
        m for m in agency_dash_empty["metrics"] if m["key"] == "approved_video_views"
    )
    assert views_metric_empty["value"] is None
    assert views_metric_empty["status"] == "unavailable"

    # Ingest two historical snapshots: t1=100, t2=250
    t1 = datetime.now(UTC) - timedelta(days=1)
    t2 = datetime.now(UTC)
    obs1 = MetricObservationInput(
        platform=SocialPlatform.YOUTUBE,
        platform_video_id="dQw4w9WgXcQ",
        metric_name="views",
        metric_value=Decimal(100),
        captured_at=t1,
        provider="youtube_data_api",
        verification_status=MetricVerificationStatus.API_VERIFIED,
        authorization_source="oauth",
    )
    obs2 = MetricObservationInput(
        platform=SocialPlatform.YOUTUBE,
        platform_video_id="dQw4w9WgXcQ",
        metric_name="views",
        metric_value=Decimal(250),
        captured_at=t2,
        provider="youtube_data_api",
        verification_status=MetricVerificationStatus.API_VERIFIED,
        authorization_source="oauth",
    )
    from uuid import UUID

    sub_uuid = UUID(sub_id)
    _, created1 = ingest_metric_snapshot(db_session, submission_id=sub_uuid, observation=obs1)
    _, created_dup = ingest_metric_snapshot(db_session, submission_id=sub_uuid, observation=obs1)
    _, created2 = ingest_metric_snapshot(db_session, submission_id=sub_uuid, observation=obs2)
    assert created1 is True
    assert created_dup is False
    assert created2 is True

    # Dashboard MUST return 250 (latest snapshot only), NEVER 350!
    agency_dash = client.get("/api/v1/agency/dashboard", headers=a1_h).json()
    views_metric = next(m for m in agency_dash["metrics"] if m["key"] == "approved_video_views")
    assert views_metric["value"] == 250.0

    # Submission metrics computes +150% growth
    summary = client.get(f"/api/v1/metrics/submissions/{sub_id}", headers=c1_h)
    assert summary.status_code == 200
    assert summary.json()["views_growth_pct"] == 150.0

    # Another creator cannot read submission metrics
    assert client.get(f"/api/v1/metrics/submissions/{sub_id}", headers=c2_h).status_code == 403

    # Growth index with missing input stores NULL score
    gi_null = compute_and_store_growth_index(
        db_session,
        entity_type="video",
        entity_id=sub_uuid,
        period_start=t1,
        period_end=t2,
        views_growth_pct=150.0,
        engagement_rate_pct=None,
        data_source="youtube_data_api",
    )
    assert gi_null.score is None
    assert gi_null.completeness_ratio == Decimal("0.5")

    gi_full = compute_and_store_growth_index(
        db_session,
        entity_type="video",
        entity_id=sub_uuid,
        period_start=t1,
        period_end=t2,
        views_growth_pct=50.0,
        engagement_rate_pct=4.0,
        data_source="youtube_data_api",
    )
    assert gi_full.score is not None
    assert float(gi_full.score) == round(0.6 * 50.0 + 0.4 * 20.0, 4)

    # Creator can list/mark own notification read; other creator denied
    notifs = client.get("/api/v1/notifications", headers=c1_h).json()
    assert len(notifs) >= 1
    nid = notifs[0]["id"]
    assert client.post(f"/api/v1/notifications/{nid}/read", headers=c2_h).status_code == 403
    assert client.post(f"/api/v1/notifications/{nid}/read", headers=c1_h).status_code == 200

    # Role boundary on dashboards
    assert client.get("/api/v1/admin/dashboard", headers=c1_h).status_code == 403
    assert client.get("/api/v1/agency/dashboard", headers=c1_h).status_code == 403
    assert client.get("/api/v1/creator/dashboard", headers=a1_h).status_code == 403


def test_fabric_outbox_disabled_gracefully_and_scrubs_secrets(db_session: Session):
    get_settings.cache_clear()
    res = dispatch_pending_outbox_events(db_session)
    assert res["status"] == "disabled"
    assert res["delivered"] == 0

    from uuid import uuid4

    ev = OutboxEvent(
        event_id=uuid4(),
        aggregate_type="user",
        aggregate_id=uuid4(),
        event_type="user.test",
        payload={"ok": True, "access_token": "secret-should-not-leak"},
    )
    db_session.add(ev)
    db_session.commit()
    envelope = build_fabric_envelope(ev)
    assert envelope["payload"]["access_token"] == "[REDACTED]"
