from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.integrations.social.base import MetricObservationInput
from app.models.analytics import GrowthIndexSnapshot, VideoMetricSnapshot
from app.models.enums import MetricVerificationStatus

GROWTH_INDEX_VERSION = "growth_index_v1"


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _ensure_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def calculate_growth_percentage(
    current_value: Decimal | float | None,
    previous_value: Decimal | float | None,
) -> float | None:
    """Compute ((current - previous) / previous) * 100.

    Returns None for missing inputs or zero previous_value (never divides by zero
    and never fabricates a percentage).
    """
    if current_value is None or previous_value is None:
        return None
    prev = Decimal(str(previous_value))
    if prev == 0:
        return None
    curr = Decimal(str(current_value))
    return float(((curr - prev) / prev) * Decimal(100))


def calculate_engagement_rate(
    *,
    views: Decimal | float | None,
    likes: Decimal | float | None = None,
    comments: Decimal | float | None = None,
    shares: Decimal | float | None = None,
) -> float | None:
    """Compute ((likes + comments + shares) / views) * 100 using available parts.

    Returns None when views is missing/zero or when all engagement components are missing.
    """
    if views is None or Decimal(str(views)) <= 0:
        return None
    components = [Decimal(str(v)) for v in (likes, comments, shares) if v is not None]
    if not components:
        return None
    return float((sum(components) / Decimal(str(views))) * Decimal(100))


def build_ingestion_key(submission_id: UUID, obs: MetricObservationInput) -> str:
    captured_iso = _ensure_utc(obs.captured_at).strftime("%Y-%m-%dT%H:%M:%SZ")
    video_ref = obs.platform_video_id or "unknown"
    return f"{obs.platform.value}:{submission_id}:{video_ref}:{obs.metric_name}:{captured_iso}:{obs.provider}"


def ingest_metric_snapshot(
    db: Session,
    *,
    submission_id: UUID,
    observation: MetricObservationInput,
) -> tuple[VideoMetricSnapshot | None, bool]:
    """Append-only idempotent snapshot insert.

    Returns (snapshot, created). Never overwrites existing historical observations.
    """
    key = build_ingestion_key(submission_id, observation)
    existing = db.scalar(
        select(VideoMetricSnapshot).where(VideoMetricSnapshot.ingestion_key == key)
    )
    if existing is not None:
        return existing, False

    snap = VideoMetricSnapshot(
        submission_id=submission_id,
        platform=observation.platform.value,
        platform_video_id=observation.platform_video_id,
        metric_name=observation.metric_name,
        metric_value=observation.metric_value,  # Remains NULL if missing
        captured_at=_ensure_utc(observation.captured_at),
        provider=observation.provider,
        verification_status=observation.verification_status.value,
        authorization_source=observation.authorization_source,
        metric_definition_version=observation.metric_definition_version,
        ingestion_key=key,
    )
    db.add(snap)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(VideoMetricSnapshot).where(VideoMetricSnapshot.ingestion_key == key)
        )
        return existing, False
    db.refresh(snap)
    return snap, True


def compute_and_store_growth_index(
    db: Session,
    *,
    entity_type: str,
    entity_id: UUID,
    period_start: datetime,
    period_end: datetime,
    views_growth_pct: float | None,
    engagement_rate_pct: float | None,
    data_source: str,
) -> GrowthIndexSnapshot:
    """Transparent, explainable Growth Index.

    Formula (v1, only when BOTH views_growth_pct and engagement_rate_pct exist):
      - Clamped views growth component (weight 0.6): max(0, min(100, views_growth_pct))
      - Clamped engagement component (weight 0.4): max(0, min(100, engagement_rate_pct * 5))
      - Score = round(0.6 * v_comp + 0.4 * e_comp, 4)
    Does NOT predict virality. Stores NULL score when inputs are insufficient.
    """
    available = [v for v in (views_growth_pct, engagement_rate_pct) if v is not None]
    completeness = Decimal(str(len(available) / 2))

    score: Decimal | None = None
    if views_growth_pct is not None and engagement_rate_pct is not None:
        v_comp = max(0.0, min(100.0, views_growth_pct))
        e_comp = max(0.0, min(100.0, engagement_rate_pct * 5.0))
        score = Decimal(str(round(0.6 * v_comp + 0.4 * e_comp, 4)))

    snapshot = GrowthIndexSnapshot(
        entity_type=entity_type,
        entity_id=entity_id,
        score=score,
        algorithm_version=GROWTH_INDEX_VERSION,
        period_start=_ensure_utc(period_start),
        period_end=_ensure_utc(period_end),
        input_metrics={
            "views_growth_pct": views_growth_pct,
            "engagement_rate_pct": engagement_rate_pct,
            "weights": {"views_growth": 0.6, "engagement_rate": 0.4},
            "note": "Historical descriptive index only; does not predict virality.",
        },
        data_source=data_source,
        completeness_ratio=completeness,
        calculated_at=_utc_now(),
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def get_submission_metrics_summary(db: Session, *, submission_id: UUID) -> dict:
    rows = db.scalars(
        select(VideoMetricSnapshot)
        .where(VideoMetricSnapshot.submission_id == submission_id)
        .order_by(VideoMetricSnapshot.captured_at.desc())
    ).all()

    latest_by_metric: dict[str, VideoMetricSnapshot] = {}
    previous_by_metric: dict[str, VideoMetricSnapshot] = {}
    for snap in rows:
        if snap.metric_name not in latest_by_metric:
            latest_by_metric[snap.metric_name] = snap
        elif snap.metric_name not in previous_by_metric:
            previous_by_metric[snap.metric_name] = snap

    def _val(name: str) -> float | None:
        s = latest_by_metric.get(name)
        if s is None or s.metric_value is None:
            return None
        return float(s.metric_value)

    def _prev(name: str) -> float | None:
        s = previous_by_metric.get(name)
        if s is None or s.metric_value is None:
            return None
        return float(s.metric_value)

    views_now = _val("views")
    views_prev = _prev("views")
    views_growth = calculate_growth_percentage(views_now, views_prev)
    eng_rate = calculate_engagement_rate(
        views=views_now,
        likes=_val("likes"),
        comments=_val("comments"),
        shares=_val("shares"),
    )

    verified_count = sum(
        1
        for s in latest_by_metric.values()
        if s.verification_status
        in (
            MetricVerificationStatus.API_VERIFIED.value,
            MetricVerificationStatus.ADMIN_VERIFIED.value,
        )
    )

    return {
        "submission_id": str(submission_id),
        "snapshot_count": len(rows),
        "verified_metric_count": verified_count,
        "views_growth_pct": views_growth,
        "engagement_rate_pct": eng_rate,
        "latest_metrics": [
            {
                "metric_name": s.metric_name,
                "metric_value": float(s.metric_value) if s.metric_value is not None else None,
                "platform": s.platform,
                "platform_video_id": s.platform_video_id,
                "captured_at": s.captured_at.isoformat(),
                "provider": s.provider,
                "verification_status": s.verification_status,
                "authorization_source": s.authorization_source,
                "metric_definition_version": s.metric_definition_version,
            }
            for s in latest_by_metric.values()
        ],
    }
