from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import UserRole
from app.models.platform import AuditLog
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.services.dashboard_service import (
    get_admin_dashboard,
    get_agency_dashboard,
    get_creator_dashboard,
)

router = APIRouter(tags=["dashboards"])


@router.get("/agency/dashboard", summary="Organization-scoped agency dashboard metrics")
def agency_dashboard(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> dict:
    return get_agency_dashboard(db, organization_ids=current_user.organization_ids)


@router.get("/creator/dashboard", summary="Creator-scoped dashboard metrics")
def creator_dashboard(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> dict:
    return get_creator_dashboard(db, creator_user_id=current_user.id)


@router.get("/admin/dashboard", summary="Platform admin dashboard metrics and integration status")
def admin_dashboard(
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    return get_admin_dashboard(db)


@router.get("/admin/audit-logs", summary="List recent audit logs (admin only)")
def admin_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    ).all()
    return [
        {
            "id": str(r.id),
            "actor_user_id": str(r.actor_user_id) if r.actor_user_id else None,
            "actor_role": r.actor_role,
            "action": r.action,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "organization_id": str(r.organization_id) if r.organization_id else None,
            "metadata": r.metadata_json,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
