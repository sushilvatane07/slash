"""Fabric Trial Notebook 04: Sync Gold Summaries to Supabase PostgreSQL.

Keeps live dashboard reads fast (sub-50ms) and ensures zero vendor lock-in:
even if Fabric Trial pauses or expires after 60 days, SLASH dashboards keep
serving the latest Gold snapshots straight from Supabase PostgreSQL.

Setup notes for Microsoft Fabric Pipelines:
- Attach `ENV_SLASH_DE` (with `psycopg2-binary` published) to this notebook.
- Do NOT put `%pip install` inside this notebook when running via a Pipeline.
- Supply `DB_HOST`, `DB_USER`, `DB_PASSWORD`, and `DATA_MODE` via Pipeline Parameters
  or Azure Key Vault (never hardcode real secrets in git).
"""

import json
import os


def sync_gold_to_supabase(
    spark,
    *,
    db_host: str | None = None,
    db_port: int = 5432,
    db_name: str = "postgres",
    db_user: str | None = None,
    db_password: str | None = None,
    data_mode: str = "prod",
    table_name: str = "gold_submission_authenticity",
) -> int:  # pragma: no cover - executes inside Fabric Spark
    import psycopg2
    from psycopg2.extras import execute_values

    host = db_host or os.environ["SUPABASE_POOLER_HOST"]
    user = db_user or os.environ["SUPABASE_FABRIC_WRITER_USER"]
    password = db_password or os.environ["SUPABASE_FABRIC_WRITER_PASSWORD"]

    if data_mode not in ("prod", "demo"):
        raise ValueError("data_mode must be 'prod' or 'demo'")

    df = spark.table(table_name)
    rows = df.collect()
    if not rows:
        print(f"No rows in {table_name}; skipping Supabase upsert.")
        return 0

    cols = [
        "id",
        "submission_id",
        "data_mode",
        "campaign_id",
        "organization_id",
        "creator_user_id",
        "platform",
        "latest_views",
        "latest_likes",
        "latest_comments",
        "latest_shares",
        "engagement_rate_pct",
        "views_growth_pct",
        "check_submission_approved",
        "check_ownership_verified",
        "check_trusted_metric_source",
        "check_account_and_campaign_clean",
        "check_anomaly_clear",
        "authenticity_status",
        "hold_reasons",
        "currency",
        "gross_estimated_amount",
        "eligible_amount",
        "verification_source",
        "snapshot_freshness_at",
        "calculated_at",
    ]
    payload = [
        tuple(
            json.dumps(row[c]) if c == "hold_reasons" and row[c] is not None else row[c]
            for c in cols
        )
        for row in rows
        if row["data_mode"] == data_mode
    ]
    if not payload:
        print(f"No rows for data_mode={data_mode} in {table_name}.")
        return 0

    conn = psycopg2.connect(
        host=host,
        port=db_port,
        dbname=db_name,
        user=user,
        password=password,
        sslmode="require",
        gssencmode="disable",
    )
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM public.gold_submission_authenticity WHERE data_mode = %s",
                    (data_mode,),
                )
                execute_values(
                    cur,
                    f"INSERT INTO public.gold_submission_authenticity ({', '.join(cols)}) VALUES %s",
                    payload,
                )
        print(f"Synced {len(payload)} rows to public.gold_submission_authenticity ({data_mode}).")
        return len(payload)
    finally:
        conn.close()
