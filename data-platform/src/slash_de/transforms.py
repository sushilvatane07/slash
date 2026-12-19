"""Portable Bronze -> Silver -> Gold analytical transformations.

Zero Fabric-specific APIs: identical logic runs on local Python, DuckDB, PySpark,
Microsoft Fabric Trial, Databricks, or any future lakehouse engine.

Data honesty guarantees:
- Deduplicates events by immutable `event_id` and snapshots by `ingestion_key`.
- Preserves missing metrics as None (never converts missing data to 0).
- Computes campaign/creator totals using ONLY the latest valid snapshot per video.
- Growth formula returns None when previous value is None or 0.
- Uses only `api_verified` or `admin_verified` observations for Gold totals.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

TRUSTED_VERIFICATION_STATUSES = frozenset({"api_verified", "admin_verified"})


def growth_pct(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None or previous == 0:
        return None
    return round(((current - previous) / previous) * 100.0, 4)


def dedupe_by_key(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for row in rows:
        k = str(row.get(key, ""))
        if not k or k in seen:
            continue
        seen.add(k)
        out.append(row)
    return out


def build_silver_layer(
    *,
    outbox_events: list[dict[str, Any]],
    campaigns: list[dict[str, Any]],
    submissions: list[dict[str, Any]],
    metric_snapshots: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    silver_events = dedupe_by_key(outbox_events, "event_id")
    silver_campaigns = dedupe_by_key(campaigns, "campaign_id")
    silver_submissions = dedupe_by_key(submissions, "submission_id")
    silver_metrics = [
        m
        for m in dedupe_by_key(metric_snapshots, "ingestion_key")
        if m.get("verification_status") in TRUSTED_VERIFICATION_STATUSES
    ]
    return {
        "silver_events": silver_events,
        "silver_campaigns": silver_campaigns,
        "silver_submissions": silver_submissions,
        "silver_video_metrics": silver_metrics,
    }


def _latest_and_previous_by_sub_metric(
    silver_metrics: list[dict[str, Any]],
) -> dict[tuple[str, str], tuple[dict[str, Any], dict[str, Any] | None]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for m in silver_metrics:
        if m.get("metric_value") is None:
            continue
        grouped[(str(m["submission_id"]), str(m["metric_name"]))].append(m)

    result: dict[tuple[str, str], tuple[dict[str, Any], dict[str, Any] | None]] = {}
    for pair, items in grouped.items():
        ordered = sorted(items, key=lambda x: str(x.get("captured_at", "")), reverse=True)
        latest = ordered[0]
        previous = ordered[1] if len(ordered) > 1 else None
        result[pair] = (latest, previous)
    return result


def build_gold_layer(silver: dict[str, list[dict[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    campaigns = {str(c["campaign_id"]): c for c in silver["silver_campaigns"]}
    submissions = silver["silver_submissions"]
    subs_by_id = {str(s["submission_id"]): s for s in submissions}
    silver_metrics = silver["silver_video_metrics"]

    latest_prev = _latest_and_previous_by_sub_metric(silver_metrics)

    # Latest views per submission (approved only for campaign/agency/creator totals)
    latest_views_by_sub: dict[str, float] = {}
    latest_date_by_sub: dict[str, str] = {}
    for (sub_id, metric_name), (latest, _prev) in latest_prev.items():
        if metric_name == "views" and latest.get("metric_value") is not None:
            latest_views_by_sub[sub_id] = float(latest["metric_value"])
            latest_date_by_sub[sub_id] = str(latest.get("captured_at", ""))[:10]

    # 1. gold_video_growth
    gold_video_growth: list[dict[str, Any]] = []
    for (sub_id, metric_name), (latest, previous) in sorted(latest_prev.items()):
        sub = subs_by_id.get(sub_id, {})
        curr_val = float(latest["metric_value"]) if latest.get("metric_value") is not None else None
        prev_val = (
            float(previous["metric_value"])
            if previous is not None and previous.get("metric_value") is not None
            else None
        )
        gold_video_growth.append(
            {
                "submission_id": sub_id,
                "campaign_id": sub.get("campaign_id"),
                "platform": latest.get("platform"),
                "metric_name": metric_name,
                "current_value": curr_val,
                "previous_value": prev_val,
                "growth_percentage": growth_pct(curr_val, prev_val),
                "captured_at": latest.get("captured_at"),
                "verification_status": latest.get("verification_status"),
            }
        )

    # 2. gold_viral_content (transparent historical growth ranking, NOT prediction)
    gold_viral_content = sorted(
        [
            row
            for row in gold_video_growth
            if row["metric_name"] == "views" and row["growth_percentage"] is not None
        ],
        key=lambda r: float(r["growth_percentage"]),
        reverse=True,
    )

    # 3. gold_campaign_performance_daily (latest snapshot per approved video, never summed history)
    daily_buckets: dict[tuple[str, str, str], list[float]] = defaultdict(list)
    for sub in submissions:
        if sub.get("status") != "approved":
            continue
        sub_id = str(sub["submission_id"])
        if sub_id in latest_views_by_sub:
            d = latest_date_by_sub[sub_id]
            daily_buckets[(d, str(sub["campaign_id"]), str(sub["platform"]))].append(
                latest_views_by_sub[sub_id]
            )
    gold_campaign_performance_daily = [
        {
            "captured_date": d,
            "campaign_id": cid,
            "platform": plat,
            "tracked_approved_videos": len(vals),
            "latest_total_views": round(sum(vals), 4),
        }
        for (d, cid, plat), vals in sorted(daily_buckets.items())
    ]

    # 4. gold_creator_performance
    creator_subs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in submissions:
        creator_subs[str(s["creator_user_id"])].append(s)
    gold_creator_performance: list[dict[str, Any]] = []
    for creator_id, csubs in sorted(creator_subs.items()):
        approved_views = [
            latest_views_by_sub[str(s["submission_id"])]
            for s in csubs
            if s.get("status") == "approved" and str(s["submission_id"]) in latest_views_by_sub
        ]
        gold_creator_performance.append(
            {
                "creator_user_id": creator_id,
                "total_submissions": len(csubs),
                "approved_submissions": sum(1 for s in csubs if s.get("status") == "approved"),
                "revision_requests": sum(1 for s in csubs if s.get("status") == "changes_requested"),
                "latest_approved_views": round(sum(approved_views), 4) if approved_views else None,
            }
        )

    # 5. gold_agency_performance
    org_camps: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in campaigns.values():
        org_camps[str(c["organization_id"])].append(c)
    org_subs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in submissions:
        org_subs[str(s["organization_id"])].append(s)
    gold_agency_performance: list[dict[str, Any]] = []
    for org_id in sorted(set(org_camps.keys()) | set(org_subs.keys())):
        oc = org_camps.get(org_id, [])
        osubs = org_subs.get(org_id, [])
        approved_views = [
            latest_views_by_sub[str(s["submission_id"])]
            for s in osubs
            if s.get("status") == "approved" and str(s["submission_id"]) in latest_views_by_sub
        ]
        gold_agency_performance.append(
            {
                "organization_id": org_id,
                "total_campaigns": len(oc),
                "published_campaigns": sum(
                    1 for c in oc if c.get("status") in ("published", "active")
                ),
                "total_submissions": len(osubs),
                "approved_submissions": sum(1 for s in osubs if s.get("status") == "approved"),
                "latest_approved_views": round(sum(approved_views), 4) if approved_views else None,
            }
        )

    # 6. gold_category_trends
    cat_buckets: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"campaigns": 0, "approved_submissions": 0, "views": []}
    )
    for c in campaigns.values():
        cat = str(c.get("category", "uncategorized"))
        cat_buckets[cat]["campaigns"] += 1
    for s in submissions:
        camp = campaigns.get(str(s["campaign_id"]))
        cat = str(camp.get("category", "uncategorized")) if camp else "uncategorized"
        if s.get("status") == "approved":
            cat_buckets[cat]["approved_submissions"] += 1
            sid = str(s["submission_id"])
            if sid in latest_views_by_sub:
                cat_buckets[cat]["views"].append(latest_views_by_sub[sid])
    gold_category_trends = [
        {
            "category": cat,
            "campaign_count": info["campaigns"],
            "approved_submissions": info["approved_submissions"],
            "latest_approved_views": round(sum(info["views"]), 4) if info["views"] else None,
        }
        for cat, info in sorted(cat_buckets.items())
    ]

    # 7. gold_submission_performance
    gold_submission_performance = [
        {
            "submission_id": str(s["submission_id"]),
            "campaign_id": str(s["campaign_id"]),
            "organization_id": str(s["organization_id"]),
            "platform": s.get("platform"),
            "status": s.get("status"),
            "current_version_number": s.get("current_version_number"),
            "latest_views": latest_views_by_sub.get(str(s["submission_id"])),
        }
        for s in sorted(submissions, key=lambda x: str(x["submission_id"]))
    ]

    return {
        "gold_campaign_performance_daily": gold_campaign_performance_daily,
        "gold_creator_performance": gold_creator_performance,
        "gold_video_growth": gold_video_growth,
        "gold_viral_content": gold_viral_content,
        "gold_agency_performance": gold_agency_performance,
        "gold_category_trends": gold_category_trends,
        "gold_submission_performance": gold_submission_performance,
    }
