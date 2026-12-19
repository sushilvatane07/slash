-- Portable ANSI / Spark SQL / DuckDB analytical definitions for SLASH Gold tables.
-- Latest valid snapshot per video only; NULL values stay NULL (never coerced to 0).

-- Latest ranked metric observations per (submission_id, metric_name)
WITH ranked_metrics AS (
  SELECT
    submission_id,
    platform,
    metric_name,
    metric_value,
    captured_at,
    verification_status,
    ROW_NUMBER() OVER (
      PARTITION BY submission_id, metric_name
      ORDER BY captured_at DESC
    ) AS rn
  FROM prod_silver_video_metrics
  WHERE metric_value IS NOT NULL
    AND verification_status IN ('api_verified', 'admin_verified')
),
latest_views AS (
  SELECT
    submission_id,
    metric_value AS latest_views,
    CAST(captured_at AS DATE) AS captured_date
  FROM ranked_metrics
  WHERE metric_name = 'views' AND rn = 1
)
SELECT
  lv.captured_date,
  s.campaign_id,
  s.platform,
  COUNT(DISTINCT s.submission_id) AS tracked_approved_videos,
  SUM(lv.latest_views) AS latest_total_views
FROM prod_silver_submissions s
INNER JOIN latest_views lv ON lv.submission_id = s.submission_id
WHERE s.status = 'approved'
GROUP BY lv.captured_date, s.campaign_id, s.platform;
