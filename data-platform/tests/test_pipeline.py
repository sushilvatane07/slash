from slash_de.storage import scrub_pii
from slash_de.transforms import build_gold_layer, build_silver_layer, growth_pct


def test_growth_pct_handles_null_and_zero():
    assert growth_pct(250, 100) == 150.0
    assert growth_pct(50, 100) == -50.0
    assert growth_pct(100, 0) is None
    assert growth_pct(None, 100) is None
    assert growth_pct(100, None) is None


def test_pii_scrubber_removes_tokens_and_emails():
    cleaned = scrub_pii(
        {
            "campaign_id": "c1",
            "email": "user@example.com",
            "access_token": "secret",
            "nested": {"refresh_token": "secret2", "platform": "youtube"},
        }
    )
    assert cleaned == {"campaign_id": "c1", "nested": {"platform": "youtube"}}


def test_silver_and_all_7_gold_tables_dedupe_and_latest_snapshot_only():
    silver = build_silver_layer(
        outbox_events=[
            {"event_id": "e1", "event_type": "campaign.published"},
            {"event_id": "e1", "event_type": "campaign.published"},
        ],
        campaigns=[
            {
                "campaign_id": "c1",
                "organization_id": "org1",
                "category": "tech",
                "status": "published",
            }
        ],
        submissions=[
            {
                "submission_id": "s1",
                "campaign_id": "c1",
                "organization_id": "org1",
                "creator_user_id": "u1",
                "platform": "youtube",
                "status": "approved",
                "current_version_number": 1,
            },
            {
                "submission_id": "s2",
                "campaign_id": "c1",
                "organization_id": "org1",
                "creator_user_id": "u2",
                "platform": "youtube",
                "status": "approved",
                "current_version_number": 1,
            },
        ],
        metric_snapshots=[
            # Duplicate row for s1 at t1
            {
                "ingestion_key": "k1",
                "submission_id": "s1",
                "platform": "youtube",
                "metric_name": "views",
                "metric_value": 100,
                "captured_at": "2026-12-18T00:00:00Z",
                "verification_status": "api_verified",
            },
            {
                "ingestion_key": "k1",
                "submission_id": "s1",
                "platform": "youtube",
                "metric_name": "views",
                "metric_value": 999,
                "captured_at": "2026-12-18T00:00:00Z",
                "verification_status": "api_verified",
            },
            # Newer snapshot for s1 at t2
            {
                "ingestion_key": "k2",
                "submission_id": "s1",
                "platform": "youtube",
                "metric_name": "views",
                "metric_value": 250,
                "captured_at": "2026-12-19T00:00:00Z",
                "verification_status": "api_verified",
            },
            # Untrusted demo_only row MUST be excluded from Silver & Gold
            {
                "ingestion_key": "k_demo",
                "submission_id": "s2",
                "platform": "youtube",
                "metric_name": "views",
                "metric_value": 50000,
                "captured_at": "2026-12-19T00:00:00Z",
                "verification_status": "demo_only",
            },
        ],
    )

    assert len(silver["silver_events"]) == 1
    assert len(silver["silver_video_metrics"]) == 2

    gold = build_gold_layer(silver)
    expected_tables = {
        "gold_campaign_performance_daily",
        "gold_creator_performance",
        "gold_video_growth",
        "gold_viral_content",
        "gold_agency_performance",
        "gold_category_trends",
        "gold_submission_performance",
    }
    assert set(gold.keys()) == expected_tables

    # Latest snapshot only (250, NEVER 350 or 50250)
    assert gold["gold_campaign_performance_daily"][0]["latest_total_views"] == 250.0
    assert gold["gold_video_growth"][0]["growth_percentage"] == 150.0
    assert gold["gold_viral_content"][0]["submission_id"] == "s1"

    # Creator u2 has NO trusted snapshots -> views MUST stay None, never 0
    u2_row = next(r for r in gold["gold_creator_performance"] if r["creator_user_id"] == "u2")
    assert u2_row["latest_approved_views"] is None
