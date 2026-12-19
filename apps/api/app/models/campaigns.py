from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import GUID, Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.db.types import StringList
from app.models.enums import (
    ApplicationStatus,
    CampaignMemberStatus,
    CampaignPlatform,
    CampaignStatus,
    CompensationType,
)


def _in_clause(values: list[str]) -> str:
    return ", ".join(f"'{v}'" for v in values)


class Campaign(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "campaigns"
    __table_args__ = (
        CheckConstraint(
            f"platform IN ({_in_clause([e.value for e in CampaignPlatform])})",
            name="platform_valid",
        ),
        CheckConstraint(
            f"compensation_type IN ({_in_clause([e.value for e in CompensationType])})",
            name="compensation_type_valid",
        ),
        CheckConstraint(
            f"status IN ({_in_clause([e.value for e in CampaignStatus])})",
            name="status_valid",
        ),
        CheckConstraint("max_creator_slots > 0", name="max_creator_slots_positive"),
        CheckConstraint(
            "compensation_amount IS NULL OR compensation_amount >= 0",
            name="compensation_amount_non_negative",
        ),
        CheckConstraint(
            "application_deadline >= applications_open_at",
            name="application_window_valid",
        ),
        CheckConstraint("campaign_end_at >= campaign_start_at", name="campaign_window_valid"),
        CheckConstraint("submission_deadline >= campaign_start_at", name="submission_after_start"),
        Index("ix_campaigns_status_platform_deadline", "status", "platform", "application_deadline"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(180), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    objective: Mapped[str] = mapped_column(String(300), nullable=False)
    client_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    platform: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    target_audience: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    required_deliverables: Mapped[str] = mapped_column(Text, nullable=False)
    creator_eligibility: Mapped[str] = mapped_column(Text, nullable=False)
    required_hashtags: Mapped[list[str]] = mapped_column(StringList(), nullable=False, default=list)
    required_mentions: Mapped[list[str]] = mapped_column(StringList(), nullable=False, default=list)
    content_guidelines: Mapped[str] = mapped_column(Text, nullable=False)
    compensation_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    compensation_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    compensation_details: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_creator_slots: Mapped[int] = mapped_column(Integer, nullable=False)
    applications_open_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    application_deadline: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    campaign_start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    campaign_end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    submission_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=CampaignStatus.DRAFT.value, index=True
    )
    created_by: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CampaignApplication(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "campaign_applications"
    __table_args__ = (
        UniqueConstraint("campaign_id", "creator_user_id", name="campaign_creator"),
        CheckConstraint(
            f"status IN ({_in_clause([e.value for e in ApplicationStatus])})",
            name="status_valid",
        ),
        Index("ix_applications_campaign_status", "campaign_id", "status"),
    )

    campaign_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    creator_user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=ApplicationStatus.PENDING.value, index=True
    )
    applied_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision_comment: Mapped[str | None] = mapped_column(Text, nullable=True)


class CampaignMember(UUIDPrimaryKeyMixin, Base):
    """Accepted creator participation record, created only in acceptance transaction."""

    __tablename__ = "campaign_members"
    __table_args__ = (
        UniqueConstraint("campaign_id", "creator_user_id", name="member_campaign_creator"),
        CheckConstraint(
            f"status IN ({_in_clause([e.value for e in CampaignMemberStatus])})",
            name="status_valid",
        ),
    )

    campaign_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    creator_user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[UUID] = mapped_column(
        GUID(),
        ForeignKey("campaign_applications.id", ondelete="RESTRICT"),
        unique=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=CampaignMemberStatus.ACTIVE.value, index=True
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
