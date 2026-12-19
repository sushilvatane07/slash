from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.models.platform import AuditLog, OutboxEvent

SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "token",
        "access_token",
        "refresh_token",
        "encrypted_access_token",
        "encrypted_refresh_token",
        "secret",
        "api_key",
        "bootstrap_secret",
    }
)


def scrub_metadata(data: dict[str, Any] | None) -> dict[str, Any]:
    if not data:
        return {}
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if key.lower() in SENSITIVE_KEYS:
            cleaned[key] = "[REDACTED]"
        elif isinstance(value, dict):
            cleaned[key] = scrub_metadata(value)
        else:
            cleaned[key] = value
    return cleaned


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: str | UUID,
    actor_user_id: UUID | None = None,
    actor_role: str | None = None,
    organization_id: UUID | None = None,
    metadata: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        organization_id=organization_id,
        metadata_json=scrub_metadata(metadata),
        ip_address=ip_address,
    )
    db.add(entry)
    return entry


def enqueue_outbox_event(
    db: Session,
    *,
    aggregate_type: str,
    aggregate_id: UUID,
    event_type: str,
    payload: dict[str, Any],
    schema_version: str = "1.0",
) -> OutboxEvent:
    event = OutboxEvent(
        event_id=uuid4(),
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        event_type=event_type,
        schema_version=schema_version,
        payload=scrub_metadata(payload),
    )
    db.add(event)
    return event
