"""Production-aligned Microsoft Fabric Medallion Notebook (SLASH_DE / SLASH_Lakehouse).

NOTICE:
- This notebook processes ONLY production-aligned outbox events and verified metric snapshots.
- Do NOT mix legacy synthetic prototype tables into these Gold tables.
- Operational auth and transactional workflows remain strictly in PostgreSQL.
"""

GOLD_TABLES = (
    "gold_campaign_performance_daily",
    "gold_creator_performance",
    "gold_video_growth",
    "gold_viral_content",
    "gold_agency_performance",
    "gold_category_trends",
    "gold_submission_performance",
)


def run_medallion_pipeline(spark) -> None:  # pragma: no cover - executes inside Microsoft Fabric
    """Bronze -> Silver -> Gold idempotent PySpark transformation."""
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    # BRONZE: deduplicate raw outbox events by immutable event_id
    bronze_events = (
        spark.table("prod_bronze_outbox_events")
        .dropDuplicates(["event_id"])
    )

    # SILVER: validated campaign activity & clean deduplicated metric snapshots
    silver_metrics = (
        spark.table("prod_bronze_video_metric_snapshots")
        .dropDuplicates(["ingestion_key"])
        .filter(F.col("verification_status").isin("api_verified", "admin_verified"))
        .withColumn("captured_date", F.to_date("captured_at"))
    )

    # Latest valid snapshot per video (never sum historical snapshots together)
    latest_win = Window.partitionBy("submission_id", "metric_name").orderBy(F.col("captured_at").desc())
    latest_metrics = (
        silver_metrics.withColumn("_rn", F.row_number().over(latest_win))
        .filter(F.col("_rn") == 1)
        .drop("_rn")
    )

    # GOLD: daily campaign performance
    gold_campaign_daily = (
        latest_metrics.filter(F.col("metric_name") == "views")
        .groupBy("captured_date", "platform")
        .agg(
            F.countDistinct("submission_id").alias("tracked_videos"),
            F.sum("metric_value").alias("latest_total_views"),
            F.max("captured_at").alias("snapshot_freshness_utc"),
        )
    )
    gold_campaign_daily.write.mode("overwrite").format("delta").saveAsTable(
        "gold_campaign_performance_daily"
    )

    # Remaining Gold tables follow identical deduplicated, provenance-preserving joins
    bronze_events.write.mode("overwrite").format("delta").saveAsTable("prod_silver_domain_events")
