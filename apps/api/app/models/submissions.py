from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.models.enums import SocialPlatform, SubmissionStatus


def _in_clause(values: list[str]) -> str:
    return ", ".join(f"'{v}'" for v in values)


class VideoSubmission(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "video_submissions"
    __table_args__ = (
        CheckConstraint(
            f"platform IN ({_in_clause([e.value for e in SocialPlatform])})",
            name="platform_valid",
        ),
        CheckConstraint(
            f"status IN ({_in_clause([e.value for e in SubmissionStatus])})",
            name="status_valid",
        ),
        CheckConstraint("current_version_number >= 1", name="version_number_positive"),
        Index("ix_submissions_org_status", "organization_id", "status"),
    )

    campaign_member_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("campaign_members.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    campaign_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("campaigns.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    organization_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    creator_user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    platform: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    current_version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SubmissionStatus.SUBMITTED.value, index=True
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    owner_channel_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    ownership_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unchecked"
    )
    last_stats_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_stats_sync_status: Mapped[str | None] = mapped_column(String(32), nullable=True)

    versions: Mapped[list["SubmissionVersion"]] = relationship(
        back_populates="submission",
        order_by="SubmissionVersion.version_number.asc()",
        cascade="all, delete-orphan",
    )
    reviews: Mapped[list["SubmissionReview"]] = relationship(
        back_populates="submission",
        order_by="SubmissionReview.reviewed_at.asc()",
        cascade="all, delete-orphan",
    )


class SubmissionVersion(UUIDPrimaryKeyMixin, Base):
    """Immutable submitted video URL version."""

    __tablename__ = "submission_versions"
    __table_args__ = (
        UniqueConstraint("submission_id", "version_number", name="submission_version_num"),
        CheckConstraint("version_number >= 1", name="version_number_positive"),
    )

    submission_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("video_submissions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    original_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    normalized_url: Mapped[str] = mapped_column(String(1000), nullable=False, index=True)
    platform_video_id: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    submission: Mapped[VideoSubmission] = relationship(back_populates="versions")


class SubmissionReview(UUIDPrimaryKeyMixin, Base):
    """Immutable review history record for a submission."""

    __tablename__ = "submission_reviews"
    __table_args__ = (
        CheckConstraint(
            f"previous_status IN ({_in_clause([e.value for e in SubmissionStatus])})",
            name="previous_status_valid",
        ),
        CheckConstraint(
            f"new_status IN ({_in_clause([e.value for e in SubmissionStatus])})",
            name="new_status_valid",
        ),
    )

    submission_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("video_submissions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submission_version_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("submission_versions.id", ondelete="RESTRICT"), nullable=False
    )
    reviewer_user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    previous_status: Mapped[str] = mapped_column(String(32), nullable=False)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    submission: Mapped[VideoSubmission] = relationship(back_populates="reviews")
