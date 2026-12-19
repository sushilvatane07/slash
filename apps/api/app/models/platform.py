from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import GUID, Base, UUIDPrimaryKeyMixin, utc_now
from app.db.types import JSONPayload
from app.models.enums import (
    AbuseReportStatus,
    DataRequestStatus,
    DataRequestType,
    DeliveryStatus,
    NotificationChannel,
    OutboxStatus,
)


def _in_clause(values: list[str]) -> str:
    return ", ".join(f"'{v}'" for v in values)


class Notification(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            f"channel IN ({_in_clause([e.value for e in NotificationChannel])})",
            name="channel_valid",
        ),
        CheckConstraint(
            f"delivery_status IN ({_in_clause([e.value for e in DeliveryStatus])})",
            name="delivery_status_valid",
        ),
        Index("ix_notifications_recipient_created", "recipient_user_id", "created_at"),
    )

    recipient_user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    deduplication_key: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(JSONPayload(), nullable=False, default=dict)
    delivery_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=DeliveryStatus.PENDING.value, index=True
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class AuditLog(UUIDPrimaryKeyMixin, Base):
    """Append-only security and domain action log."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_resource", "resource_type", "resource_id"),
        Index("ix_audit_logs_org_created", "organization_id", "created_at"),
    )

    actor_user_id: Mapped[UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role: Mapped[str | None] = mapped_column(String(24), nullable=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(120), nullable=False)
    organization_id: Mapped[UUID | None] = mapped_column(GUID(), nullable=True, index=True)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSONPayload(), nullable=False, default=dict)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )


class OutboxEvent(UUIDPrimaryKeyMixin, Base):
    """Transactional outbox record for idempotent Fabric analytics export."""

    __tablename__ = "outbox_events"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({_in_clause([e.value for e in OutboxStatus])})",
            name="status_valid",
        ),
        Index("ix_outbox_status_next_retry", "status", "next_retry_at"),
    )

    event_id: Mapped[UUID] = mapped_column(GUID(), unique=True, nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    aggregate_id: Mapped[UUID] = mapped_column(GUID(), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    schema_version: Mapped[str] = mapped_column(String(24), nullable=False, default="1.0")
    payload: Mapped[dict] = mapped_column(JSONPayload(), nullable=False, default=dict)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=OutboxStatus.PENDING.value
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    next_retry_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AbuseReport(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "abuse_reports"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({_in_clause([e.value for e in AbuseReportStatus])})",
            name="status_valid",
        ),
    )

    reporter_user_id: Mapped[UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    target_type: Mapped[str] = mapped_column(String(48), nullable=False)
    target_id: Mapped[str] = mapped_column(String(120), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=AbuseReportStatus.OPEN.value, index=True
    )
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DataRequest(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "data_requests"
    __table_args__ = (
        CheckConstraint(
            f"request_type IN ({_in_clause([e.value for e in DataRequestType])})",
            name="request_type_valid",
        ),
        CheckConstraint(
            f"status IN ({_in_clause([e.value for e in DataRequestStatus])})",
            name="status_valid",
        ),
    )

    user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    request_type: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=DataRequestStatus.PENDING.value, index=True
    )
    handled_by: Mapped[UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
