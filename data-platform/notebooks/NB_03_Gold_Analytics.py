"""Fabric Trial Notebook 03: Gold Analytics Tables (all 7 open Delta tables).

Portable ANSI/PySpark Delta output ready for Power BI on Fabric Trial OR
immediate migration to Databricks / DuckDB / Trino / PostgreSQL after trial ends.
"""

import os

TABLE_PREFIX = os.getenv("SLASH_DE_TABLE_PREFIX", "prod_")


def run_gold(spark) -> None:  # pragma: no cover - executes in Spark/Fabric
    from pyspark.sql import Window
    from pyspark.sql import functions as F

    campaigns = spark.table(f"{TABLE_PREFIX}silver_campaigns")
    subs = spark.table(f"{TABLE_PREFIX}silver_submissions")
    metrics = spark.table(f"{TABLE_PREFIX}silver_video_metrics").filter(
        F.col("metric_value").isNotNull()
    )

    win = Window.partitionBy("submission_id", "metric_name").orderBy(F.col("captured_at").desc())
    ranked = metrics.withColumn("rn", F.row_number().over(win))
    latest = ranked.filter(F.col("rn") == 1).drop("rn")
    previous = ranked.filter(F.col("rn") == 2).select(
        "submission_id",
        "metric_name",
        F.col("metric_value").alias("previous_value"),
    )

    # 1. gold_video_growth
    video_growth = (
        latest.join(previous, ["submission_id", "metric_name"], "left")
        .join(subs.select("submission_id", "campaign_id"), "submission_id", "left")
        .withColumn(
            "growth_percentage",
            F.when(
                (F.col("previous_value").isNotNull()) & (F.col("previous_value") != 0),
                F.round(
                    ((F.col("metric_value") - F.col("previous_value")) / F.col("previous_value"))
                    * 100.0,
                    4,
                ),
            ).otherwise(F.lit(None)),
        )
    )
    video_growth.write.mode("overwrite").format("delta").saveAsTable("gold_video_growth")

    # 2. gold_viral_content (transparent growth-ranked views, NOT prediction)
    (
        video_growth.filter(
            (F.col("metric_name") == "views") & F.col("growth_percentage").isNotNull()
        )
        .orderBy(F.col("growth_percentage").desc())
        .write.mode("overwrite")
        .format("delta")
        .saveAsTable("gold_viral_content")
    )

    latest_views = latest.filter(F.col("metric_name") == "views").select(
        "submission_id",
        F.col("metric_value").alias("latest_views"),
        F.to_date("captured_at").alias("captured_date"),
    )
    latest_likes = latest.filter(F.col("metric_name") == "likes").select(
        "submission_id",
        F.col("metric_value").alias("latest_likes"),
    )
    latest_comments = latest.filter(F.col("metric_name") == "comments").select(
        "submission_id",
        F.col("metric_value").alias("latest_comments"),
    )
    latest_shares = latest.filter(F.col("metric_name") == "shares").select(
        "submission_id",
        F.col("metric_value").alias("latest_shares"),
    )
    latest_all = (
        latest_views.join(latest_likes, "submission_id", "left")
        .join(latest_comments, "submission_id", "left")
        .join(latest_shares, "submission_id", "left")
        .withColumn(
            "engagement_rate_pct",
            F.when(
                (F.col("latest_views").isNotNull())
                & (F.col("latest_views") > 0)
                & (
                    F.col("latest_likes").isNotNull()
                    | F.col("latest_comments").isNotNull()
                    | F.col("latest_shares").isNotNull()
                ),
                F.round(
                    (
                        (
                            F.coalesce(F.col("latest_likes"), F.lit(0.0))
                            + F.coalesce(F.col("latest_comments"), F.lit(0.0))
                            + F.coalesce(F.col("latest_shares"), F.lit(0.0))
                        )
                        / F.col("latest_views")
                    )
                    * 100.0,
                    4,
                ),
            ).otherwise(F.lit(None)),
        )
    )

    # 3. gold_campaign_performance_daily
    (
        subs.filter(F.col("status") == "approved")
        .join(latest_all, "submission_id", "inner")
        .groupBy("captured_date", "campaign_id", "platform")
        .agg(
            F.countDistinct("submission_id").alias("tracked_approved_videos"),
            F.sum("latest_views").alias("latest_total_views"),
            F.sum("latest_likes").alias("latest_total_likes"),
            F.sum("latest_comments").alias("latest_total_comments"),
            F.sum("latest_shares").alias("latest_total_shares"),
        )
        .write.mode("overwrite")
        .format("delta")
        .saveAsTable("gold_campaign_performance_daily")
    )

    # 4. gold_creator_performance
    (
        subs.join(latest_views, "submission_id", "left")
        .groupBy("creator_user_id")
        .agg(
            F.countDistinct("submission_id").alias("total_submissions"),
            F.sum(F.when(F.col("status") == "approved", 1).otherwise(0)).alias(
                "approved_submissions"
            ),
            F.sum(F.when(F.col("status") == "changes_requested", 1).otherwise(0)).alias(
                "revision_requests"
            ),
            F.sum(F.when(F.col("status") == "approved", F.col("latest_views"))).alias(
                "latest_approved_views"
            ),
        )
        .write.mode("overwrite")
        .format("delta")
        .saveAsTable("gold_creator_performance")
    )

    # 5. gold_agency_performance
    (
        campaigns.select("campaign_id", "organization_id", "status")
        .join(
            subs.join(latest_views, "submission_id", "left").select(
                "campaign_id", "submission_id", F.col("status").alias("sub_status"), "latest_views"
            ),
            "campaign_id",
            "left",
        )
        .groupBy("organization_id")
        .agg(
            F.countDistinct("campaign_id").alias("total_campaigns"),
            F.countDistinct("submission_id").alias("total_submissions"),
            F.sum(F.when(F.col("sub_status") == "approved", F.col("latest_views"))).alias(
                "latest_approved_views"
            ),
        )
        .write.mode("overwrite")
        .format("delta")
        .saveAsTable("gold_agency_performance")
    )

    # 6. gold_category_trends
    (
        campaigns.select("campaign_id", "category")
        .join(
            subs.filter(F.col("status") == "approved")
            .join(latest_views, "submission_id", "left")
            .select("campaign_id", "submission_id", "latest_views"),
            "campaign_id",
            "left",
        )
        .groupBy("category")
        .agg(
            F.countDistinct("campaign_id").alias("campaign_count"),
            F.countDistinct("submission_id").alias("approved_submissions"),
            F.sum("latest_views").alias("latest_approved_views"),
        )
        .write.mode("overwrite")
        .format("delta")
        .saveAsTable("gold_category_trends")
    )

    # 7. gold_submission_performance
    (
        subs.join(
            latest_all.select(
                "submission_id",
                "latest_views",
                "latest_likes",
                "latest_comments",
                "latest_shares",
                "engagement_rate_pct",
            ),
            "submission_id",
            "left",
        )
        .select(
            "submission_id",
            "campaign_id",
            "organization_id",
            "platform",
            "status",
            "current_version_number",
            "latest_views",
            "latest_likes",
            "latest_comments",
            "latest_shares",
            "engagement_rate_pct",
        )
        .write.mode("overwrite")
        .format("delta")
        .saveAsTable("gold_submission_performance")
    )
