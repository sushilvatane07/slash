from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import GUID, Base, UUIDPrimaryKeyMixin, utc_now
from app.db.types import JSONPayload
from app.models.enums import (
    AnalyticsDataMode,
    AuthenticityStatus,
    MetricVerificationStatus,
    SocialPlatform,
)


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


class GoldSubmissionAuthenticity(UUIDPrimaryKeyMixin, Base):
    """Gold-layer submission authenticity evaluation & earnings eligibility."""

    __tablename__ = "gold_submission_authenticity"
    __table_args__ = (
        UniqueConstraint("submission_id", "data_mode", name="uq_gold_sub_auth_sub_mode"),
        CheckConstraint(
            f"data_mode IN ({_in_clause([e.value for e in AnalyticsDataMode])})",
            name="gold_sub_auth_mode_valid",
        ),
        CheckConstraint(
            f"authenticity_status IN ({_in_clause([e.value for e in AuthenticityStatus])})",
            name="gold_sub_auth_status_valid",
        ),
        CheckConstraint(
            f"platform IN ({_in_clause([e.value for e in SocialPlatform])})",
            name="gold_sub_auth_platform_valid",
        ),
        CheckConstraint(
            "gross_estimated_amount IS NULL OR gross_estimated_amount >= 0",
            name="gold_sub_auth_gross_non_neg",
        ),
        CheckConstraint(
            "eligible_amount IS NULL OR eligible_amount >= 0",
            name="gold_sub_auth_eligible_non_neg",
        ),
        Index("ix_gold_sub_auth_creator_mode", "creator_user_id", "data_mode"),
        Index("ix_gold_sub_auth_org_mode", "organization_id", "data_mode"),
        Index("ix_gold_sub_auth_status_mode", "authenticity_status", "data_mode"),
    )

    submission_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("video_submissions.id", ondelete="CASCADE"), nullable=False
    )
    data_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    campaign_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    creator_user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    platform: Mapped[str] = mapped_column(String(24), nullable=False)
    latest_views: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_likes: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_comments: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_shares: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    engagement_rate_pct: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    views_growth_pct: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    check_submission_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    check_ownership_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    check_trusted_metric_source: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    check_account_and_campaign_clean: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    check_anomaly_clear: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    authenticity_status: Mapped[str] = mapped_column(String(32), nullable=False)
    hold_reasons: Mapped[list] = mapped_column(JSONPayload(), nullable=False, default=list)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    gross_estimated_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    eligible_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    verification_source: Mapped[str] = mapped_column(String(48), nullable=False)
    snapshot_freshness_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class GoldCreatorEarningsSummary(UUIDPrimaryKeyMixin, Base):
    """Gold-layer creator rollup served directly to the creator dashboard."""

    __tablename__ = "gold_creator_earnings_summary"
    __table_args__ = (
        UniqueConstraint("creator_user_id", "data_mode", name="uq_gold_creator_mode"),
        CheckConstraint(
            f"data_mode IN ({_in_clause([e.value for e in AnalyticsDataMode])})",
            name="gold_creator_mode_valid",
        ),
    )

    creator_user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    data_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    total_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    approved_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    eligible_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    on_hold_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latest_views: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_likes: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_comments: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_shares: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    estimated_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    on_hold_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    eligible_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    snapshot_freshness_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class GoldAgencyPerformanceSummary(UUIDPrimaryKeyMixin, Base):
    """Gold-layer agency rollup served directly to the agency dashboard."""

    __tablename__ = "gold_agency_performance_summary"
    __table_args__ = (
        UniqueConstraint("organization_id", "data_mode", name="uq_gold_agency_mode"),
        CheckConstraint(
            f"data_mode IN ({_in_clause([e.value for e in AnalyticsDataMode])})",
            name="gold_agency_mode_valid",
        ),
    )

    organization_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    data_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    total_campaigns: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    approved_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    eligible_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    on_hold_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latest_views: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_likes: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_comments: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_shares: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    engagement_rate_pct: Mapped[Decimal | None] = mapped_column(Numeric(10, 4), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    estimated_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    on_hold_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    eligible_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    snapshot_freshness_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class GoldPlatformOverviewSummary(UUIDPrimaryKeyMixin, Base):
    """Gold-layer platform rollup served directly to the admin dashboard."""

    __tablename__ = "gold_platform_overview_summary"
    __table_args__ = (
        UniqueConstraint("data_mode", name="uq_gold_platform_mode"),
        CheckConstraint(
            f"data_mode IN ({_in_clause([e.value for e in AnalyticsDataMode])})",
            name="gold_platform_mode_valid",
        ),
    )

    data_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    tracked_campaigns: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    tracked_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    approved_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    eligible_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    on_hold_submissions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latest_views: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_likes: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_comments: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    latest_shares: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    estimated_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    on_hold_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    eligible_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    snapshot_freshness_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
