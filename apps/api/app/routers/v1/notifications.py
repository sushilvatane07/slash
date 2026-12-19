from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import DeliveryStatus
from app.models.platform import Notification
from app.permissions.dependencies import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", summary="List current user's notifications")
def list_my_notifications(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(
        select(Notification)
        .where(Notification.recipient_user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
    ).all()
    return [
        {
            "id": str(n.id),
            "event_type": n.event_type,
            "channel": n.channel,
            "title": n.title,
            "body": n.body,
            "delivery_status": n.delivery_status,
            "attempts": n.attempts,
            "last_error": n.last_error,
            "read_at": n.read_at.isoformat() if n.read_at else None,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@router.post("/{notification_id}/read", summary="Mark own notification as read")
def mark_notification_read(
    notification_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    notif = db.get(Notification, notification_id)
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    if notif.recipient_user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify another user's notification",
        )
    notif.read_at = datetime.now(UTC)
    notif.delivery_status = DeliveryStatus.READ.value
    db.commit()
    return {"id": str(notif.id), "delivery_status": notif.delivery_status, "read_at": notif.read_at.isoformat()}
