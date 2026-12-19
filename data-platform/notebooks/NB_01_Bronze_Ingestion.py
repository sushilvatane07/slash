"""Fabric Trial Notebook 01: Bronze Ingestion (Portable Delta / JSONL).

Workspace: SLASH_DE
Lakehouse: SLASH_Lakehouse

No proprietary mssparkutils dependency: reads open files from configurable BRONZE_URI
so this notebook runs identically on Fabric Trial, Databricks, or local PySpark.
Handles empty JSONL files cleanly with explicit schemas so NB_02 and NB_03 never fail.
"""

import os

BRONZE_URI = os.getenv("SLASH_DE_BRONZE_URI", "Files/prod/bronze")
TABLE_PREFIX = os.getenv("SLASH_DE_TABLE_PREFIX", "prod_")


def run_bronze(spark) -> None:  # pragma: no cover - executes in Spark/Fabric
    from pyspark.sql.types import DoubleType, LongType, StringType, StructField, StructType

    schemas = {
        "outbox_events": (
            "event_id",
            StructType(
                [
                    StructField("event_id", StringType(), True),
                    StructField("aggregate_type", StringType(), True),
                    StructField("aggregate_id", StringType(), True),
                    StructField("event_type", StringType(), True),
                    StructField("schema_version", StringType(), True),
                    StructField("occurred_at", StringType(), True),
                    StructField("payload", StringType(), True),
                ]
            ),
        ),
        "campaigns": (
            "campaign_id",
            StructType(
                [
                    StructField("campaign_id", StringType(), True),
                    StructField("organization_id", StringType(), True),
                    StructField("platform", StringType(), True),
                    StructField("category", StringType(), True),
                    StructField("compensation_type", StringType(), True),
                    StructField("status", StringType(), True),
                    StructField("max_creator_slots", LongType(), True),
                    StructField("created_at", StringType(), True),
                    StructField("published_at", StringType(), True),
                ]
            ),
        ),
        "submissions": (
            "submission_id",
            StructType(
                [
                    StructField("submission_id", StringType(), True),
                    StructField("campaign_id", StringType(), True),
                    StructField("organization_id", StringType(), True),
                    StructField("creator_user_id", StringType(), True),
                    StructField("platform", StringType(), True),
                    StructField("current_version_number", LongType(), True),
                    StructField("status", StringType(), True),
                    StructField("submitted_at", StringType(), True),
                ]
            ),
        ),
        "video_metric_snapshots": (
            "ingestion_key",
            StructType(
                [
                    StructField("ingestion_key", StringType(), True),
                    StructField("submission_id", StringType(), True),
                    StructField("platform", StringType(), True),
                    StructField("platform_video_id", StringType(), True),
                    StructField("metric_name", StringType(), True),
                    StructField("metric_value", DoubleType(), True),
                    StructField("captured_at", StringType(), True),
                    StructField("provider", StringType(), True),
                    StructField("verification_status", StringType(), True),
                    StructField("authorization_source", StringType(), True),
                    StructField("metric_definition_version", StringType(), True),
                ]
            ),
        ),
    }

    for name, (dedup_key, schema) in schemas.items():
        path = f"{BRONZE_URI}/{name}.jsonl"
        df = spark.read.schema(schema).json(path)
        if dedup_key in df.columns:
            df = df.dropDuplicates([dedup_key])
        df.write.mode("overwrite").format("delta").saveAsTable(f"{TABLE_PREFIX}bronze_{name}")
        print(f"Wrote {TABLE_PREFIX}bronze_{name} ({df.count()} rows)")
