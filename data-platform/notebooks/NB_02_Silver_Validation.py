"""Fabric Trial Notebook 02: Silver Validation & Deduplication.

Enforces data honesty:
- Drops duplicate rows by immutable keys.
- Retains only `api_verified` and `admin_verified` metric observations.
- Never converts NULL metric values to 0.
"""

import os

TABLE_PREFIX = os.getenv("SLASH_DE_TABLE_PREFIX", "prod_")


def run_silver(spark) -> None:  # pragma: no cover - executes in Spark/Fabric
    from pyspark.sql import functions as F

    spark.table(f"{TABLE_PREFIX}bronze_outbox_events").dropDuplicates(["event_id"]).write.mode(
        "overwrite"
    ).format("delta").saveAsTable(f"{TABLE_PREFIX}silver_events")

    spark.table(f"{TABLE_PREFIX}bronze_campaigns").dropDuplicates(["campaign_id"]).write.mode(
        "overwrite"
    ).format("delta").saveAsTable(f"{TABLE_PREFIX}silver_campaigns")

    spark.table(f"{TABLE_PREFIX}bronze_submissions").dropDuplicates(["submission_id"]).write.mode(
        "overwrite"
    ).format("delta").saveAsTable(f"{TABLE_PREFIX}silver_submissions")

    (
        spark.table(f"{TABLE_PREFIX}bronze_video_metric_snapshots")
        .dropDuplicates(["ingestion_key"])
        .filter(F.col("verification_status").isin("api_verified", "admin_verified"))
        .write.mode("overwrite")
        .format("delta")
        .saveAsTable(f"{TABLE_PREFIX}silver_video_metrics")
    )
