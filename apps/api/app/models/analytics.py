from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import GUID, Base, UUIDPrimaryKeyMixin, utc_now
from app.db.types import JSONPayload
from app.models.enums import MetricVerificationStatus, SocialPlatform


def _in_clause(values: list[str]) -> str:
    return ", ".join(f"'{v}'" for v in values)


class VideoMetricSnapshot(UUIDPrimaryKeyMixin, Base):
    """Append-only historical metric observation. Missing values stay NULL."""

    __tablename__ = "video_metric_snapshots"
    __table_args__ = (
        CheckConstraint(
            f"platform IN ({_in_clause([e.value for e in SocialPlatform])})",
            name="platform_valid",
        ),
        CheckConstraint(
            f"verification_status IN ({_in_clause([e.value for e in MetricVerificationStatus])})",
            name="verification_status_valid",
        ),
        CheckConstraint(
            "metric_value IS NULL OR metric_value >= 0",
            name="metric_value_non_negative",
        ),
        Index(
            "ix_metric_snapshots_lookup",
            "submission_id",
            "metric_name",
            "captured_at",
        ),
    )

    submission_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("video_submissions.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    platform: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    platform_video_id: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    metric_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    metric_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    captured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(80), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    authorization_source: Mapped[str] = mapped_column(String(80), nullable=False)
    metric_definition_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    ingestion_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class GrowthIndexSnapshot(UUIDPrimaryKeyMixin, Base):
    """Explainable Growth Index output. Score is NULL when inputs are insufficient."""

    __tablename__ = "growth_index_snapshots"
    __table_args__ = (
        CheckConstraint(
            "entity_type IN ('video', 'campaign', 'creator')",
            name="entity_type_valid",
        ),
        CheckConstraint(
            "completeness_ratio IS NULL OR (completeness_ratio >= 0 AND completeness_ratio <= 1)",
            name="completeness_ratio_range",
        ),
        Index("ix_growth_index_entity", "entity_type", "entity_id", "calculated_at"),
    )

    entity_type: Mapped[str] = mapped_column(String(24), nullable=False)
    entity_id: Mapped[UUID] = mapped_column(GUID(), nullable=False)
    score: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    algorithm_version: Mapped[str] = mapped_column(String(32), nullable=False)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    input_metrics: Mapped[dict] = mapped_column(JSONPayload(), nullable=False, default=dict)
    data_source: Mapped[str] = mapped_column(String(120), nullable=False)
    completeness_ratio: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
