"""Portable storage helpers using standard open JSONL / Parquet layouts.

Everything writes to directory-partitioned open formats so leaving Microsoft Fabric
Trial is a file copy (OneLake -> ADLS / S3 / GCS / local) with zero rewrites.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "token",
        "access_token",
        "refresh_token",
        "encrypted_access_token",
        "encrypted_refresh_token",
        "secret",
        "api_key",
        "email",
        "business_email",
    }
)


def scrub_pii(obj: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for k, v in obj.items():
        if k.lower() in SENSITIVE_KEYS:
            continue
        cleaned[k] = scrub_pii(v) if isinstance(v, dict) else v
    return cleaned


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True, default=str) + "\n")
    return path


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def extract_bronze_from_sqlite(sqlite_path: str | Path, out_dir: Path) -> dict[str, int]:
    """Extract PII-minimized Bronze snapshots directly from a SQLite operational DB.

    Mirrors the exact PostgreSQL outbox extraction contract used in production.
    """
    conn = sqlite3.connect(str(sqlite_path))
    conn.row_factory = sqlite3.Row
    try:
        outbox_rows = [
            {
                "event_id": r["event_id"],
                "aggregate_type": r["aggregate_type"],
                "aggregate_id": r["aggregate_id"],
                "event_type": r["event_type"],
                "schema_version": r["schema_version"],
                "occurred_at": r["created_at"],
                "payload": scrub_pii(json.loads(r["payload"] or "{}")),
            }
            for r in conn.execute(
                "SELECT event_id, aggregate_type, aggregate_id, event_type, schema_version, created_at, payload FROM outbox_events"
            ).fetchall()
        ]
        campaigns_rows = [
            {
                "campaign_id": r["id"],
                "organization_id": r["organization_id"],
                "platform": r["platform"],
                "category": r["category"],
                "compensation_type": r["compensation_type"],
                "status": r["status"],
                "max_creator_slots": r["max_creator_slots"],
                "created_at": r["created_at"],
                "published_at": r["published_at"],
            }
            for r in conn.execute(
                "SELECT id, organization_id, platform, category, compensation_type, status, max_creator_slots, created_at, published_at FROM campaigns"
            ).fetchall()
        ]
        submissions_rows = [
            {
                "submission_id": r["id"],
                "campaign_id": r["campaign_id"],
                "organization_id": r["organization_id"],
                "creator_user_id": r["creator_user_id"],
                "platform": r["platform"],
                "current_version_number": r["current_version_number"],
                "status": r["status"],
                "submitted_at": r["submitted_at"],
            }
            for r in conn.execute(
                "SELECT id, campaign_id, organization_id, creator_user_id, platform, current_version_number, status, submitted_at FROM video_submissions"
            ).fetchall()
        ]
        metric_rows = [
            {
                "ingestion_key": r["ingestion_key"],
                "submission_id": r["submission_id"],
                "platform": r["platform"],
                "platform_video_id": r["platform_video_id"],
                "metric_name": r["metric_name"],
                "metric_value": float(r["metric_value"]) if r["metric_value"] is not None else None,
                "captured_at": r["captured_at"],
                "provider": r["provider"],
                "verification_status": r["verification_status"],
                "authorization_source": r["authorization_source"],
                "metric_definition_version": r["metric_definition_version"],
            }
            for r in conn.execute(
                """
                SELECT ingestion_key, submission_id, platform, platform_video_id,
                       metric_name, metric_value, captured_at, provider,
                       verification_status, authorization_source, metric_definition_version
                FROM video_metric_snapshots
                """
            ).fetchall()
        ]
    finally:
        conn.close()

    bronze_dir = out_dir / "bronze"
    write_jsonl(bronze_dir / "outbox_events.jsonl", outbox_rows)
    write_jsonl(bronze_dir / "campaigns.jsonl", campaigns_rows)
    write_jsonl(bronze_dir / "submissions.jsonl", submissions_rows)
    write_jsonl(bronze_dir / "video_metric_snapshots.jsonl", metric_rows)

    return {
        "outbox_events": len(outbox_rows),
        "campaigns": len(campaigns_rows),
        "submissions": len(submissions_rows),
        "video_metric_snapshots": len(metric_rows),
    }
