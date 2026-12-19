from datetime import UTC, datetime
from math import ceil
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.integrations.social.adapters import get_integration_statuses
from app.models.campaigns import Campaign
from app.models.enums import (
    AbuseReportStatus,
    CampaignStatus,
    DataRequestStatus,
    DataRequestType,
    OutboxStatus,
    UserRole,
    UserStatus,
)
from app.models.identity import Organization, User
from app.models.platform import AbuseReport, DataRequest, OutboxEvent
from app.permissions.dependencies import AuthenticatedUser, get_current_user, require_roles
from app.services.audit import record_audit_log

router = APIRouter(tags=["admin-ops"])


class UserStatusUpdateRequest(BaseModel):
    status: Literal["active", "disabled"]
    reason: str | None = Field(default=None, max_length=1000)


class CampaignModerateRequest(BaseModel):
    status: Literal["paused", "archived", "published"]
    reason: str = Field(min_length=3, max_length=1000)


class AbuseReportCreateRequest(BaseModel):
    target_type: Literal["campaign", "organization", "submission", "user"]
    target_id: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=10, max_length=2000)


class AbuseReportResolveRequest(BaseModel):
    status: Literal["under_review", "resolved", "dismissed"]
    resolution_note: str | None = Field(default=None, max_length=2000)


class DataRequestCreateRequest(BaseModel):
    request_type: Literal["access", "deletion"]
    notes: str | None = Field(default=None, max_length=2000)


class DataRequestHandleRequest(BaseModel):
    status: Literal["in_progress", "completed", "rejected"]
    notes: str | None = Field(default=None, max_length=2000)


@router.get("/admin/users", summary="List platform users (admin only)")
def admin_list_users(
    role: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(User)
    count_stmt = select(func.count()).select_from(User)
    if role:
        stmt = stmt.where(User.role == role)
        count_stmt = count_stmt.where(User.role == role)
    if status_filter:
        stmt = stmt.where(User.status == status_filter)
        count_stmt = count_stmt.where(User.status == status_filter)
    total = db.scalar(count_stmt) or 0
    rows = db.scalars(
        stmt.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return {
        "items": [
            {
                "id": str(u.id),
                "email": u.email,
                "role": u.role,
                "status": u.status,
                "email_verified": u.email_verified_at is not None,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                "created_at": u.created_at.isoformat(),
            }
            for u in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": ceil(total / page_size) if total > 0 else 0,
    }


@router.post("/admin/users/{user_id}/status", summary="Activate or disable a user (admin only)")
def admin_update_user_status(
    user_id: UUID,
    payload: UserStatusUpdateRequest,
    request: Request,
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == admin.id and payload.status == UserStatus.DISABLED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Administrators cannot disable their own account",
        )
    previous = user.status
    user.status = payload.status
    record_audit_log(
        db,
        action="admin.user_status_changed",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=admin.id,
        actor_role="admin",
        metadata={"previous_status": previous, "new_status": payload.status, "reason": payload.reason},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"id": str(user.id), "status": user.status}


@router.get("/admin/campaigns", summary="List all campaigns for moderation (admin only)")
def admin_list_campaigns(
    status_filter: str | None = Query(default=None, alias="status"),
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(Campaign, Organization.legal_name)
        .join(Organization, Organization.id == Campaign.organization_id)
    )
    if status_filter:
        stmt = stmt.where(Campaign.status == status_filter)
    rows = db.execute(stmt.order_by(Campaign.updated_at.desc()).limit(100)).all()
    return [
        {
            "id": str(c.id),
            "title": c.title,
            "slug": c.slug,
            "organization_name": org_name,
            "platform": c.platform,
            "category": c.category,
            "status": c.status,
            "application_deadline": c.application_deadline.isoformat(),
            "updated_at": c.updated_at.isoformat(),
        }
        for c, org_name in rows
    ]


@router.post("/admin/campaigns/{campaign_id}/moderate", summary="Moderate a campaign (admin only)")
def admin_moderate_campaign(
    campaign_id: UUID,
    payload: CampaignModerateRequest,
    request: Request,
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
    previous = campaign.status
    campaign.status = payload.status
    if payload.status == CampaignStatus.PUBLISHED.value and campaign.published_at is None:
        campaign.published_at = datetime.now(UTC)
    record_audit_log(
        db,
        action="admin.campaign_moderated",
        resource_type="campaign",
        resource_id=campaign.id,
        actor_user_id=admin.id,
        actor_role="admin",
        organization_id=campaign.organization_id,
        metadata={"previous_status": previous, "new_status": payload.status, "reason": payload.reason},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"id": str(campaign.id), "status": campaign.status}


@router.post("/reports", status_code=status.HTTP_201_CREATED, summary="Submit an abuse report")
def create_abuse_report(
    payload: AbuseReportCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    report = AbuseReport(
        reporter_user_id=current_user.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason.strip(),
        status=AbuseReportStatus.OPEN.value,
    )
    db.add(report)
    db.flush()
    record_audit_log(
        db,
        action="abuse_report.created",
        resource_type="abuse_report",
        resource_id=report.id,
        actor_user_id=current_user.id,
        actor_role=current_user.role.value,
        metadata={"target_type": payload.target_type, "target_id": payload.target_id},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"id": str(report.id), "status": report.status}


@router.get("/admin/reports", summary="List abuse reports (admin only)")
def admin_list_reports(
    status_filter: str | None = Query(default=None, alias="status"),
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = select(AbuseReport)
    if status_filter:
        stmt = stmt.where(AbuseReport.status == status_filter)
    rows = db.scalars(stmt.order_by(AbuseReport.created_at.desc()).limit(100)).all()
    return [
        {
            "id": str(r.id),
            "reporter_user_id": str(r.reporter_user_id) if r.reporter_user_id else None,
            "target_type": r.target_type,
            "target_id": r.target_id,
            "reason": r.reason,
            "status": r.status,
            "resolution_note": r.resolution_note,
            "created_at": r.created_at.isoformat(),
            "resolved_at": r.resolved_at.isoformat() if r.resolved_at else None,
        }
        for r in rows
    ]


@router.post("/admin/reports/{report_id}/resolve", summary="Resolve or dismiss an abuse report")
def admin_resolve_report(
    report_id: UUID,
    payload: AbuseReportResolveRequest,
    request: Request,
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    report = db.get(AbuseReport, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    report.status = payload.status
    report.resolution_note = payload.resolution_note.strip() if payload.resolution_note else None
    report.resolved_by = admin.id
    report.resolved_at = datetime.now(UTC) if payload.status in ("resolved", "dismissed") else None
    record_audit_log(
        db,
        action="admin.abuse_report_updated",
        resource_type="abuse_report",
        resource_id=report.id,
        actor_user_id=admin.id,
        actor_role="admin",
        metadata={"status": payload.status},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"id": str(report.id), "status": report.status}


@router.post(
    "/data-requests",
    status_code=status.HTTP_201_CREATED,
    summary="Submit a personal data access or deletion request",
)
def create_data_request(
    payload: DataRequestCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    req = DataRequest(
        user_id=current_user.id,
        request_type=DataRequestType(payload.request_type).value,
        status=DataRequestStatus.PENDING.value,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(req)
    db.flush()
    if payload.request_type == DataRequestType.DELETION.value:
        user = db.get(User, current_user.id)
        if user is not None:
            user.status = UserStatus.PENDING_DELETION.value
    record_audit_log(
        db,
        action="privacy.data_request_created",
        resource_type="data_request",
        resource_id=req.id,
        actor_user_id=current_user.id,
        actor_role=current_user.role.value,
        metadata={"request_type": payload.request_type},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"id": str(req.id), "request_type": req.request_type, "status": req.status}


@router.get("/admin/data-requests", summary="List privacy access/deletion requests (admin only)")
def admin_list_data_requests(
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(select(DataRequest).order_by(DataRequest.created_at.desc()).limit(100)).all()
    return [
        {
            "id": str(r.id),
            "user_id": str(r.user_id),
            "request_type": r.request_type,
            "status": r.status,
            "notes": r.notes,
            "created_at": r.created_at.isoformat(),
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        }
        for r in rows
    ]


@router.post("/admin/data-requests/{request_id}/handle", summary="Update data request status")
def admin_handle_data_request(
    request_id: UUID,
    payload: DataRequestHandleRequest,
    request: Request,
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    req = db.get(DataRequest, request_id)
    if req is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Data request not found")
    req.status = payload.status
    req.handled_by = admin.id
    req.notes = payload.notes.strip() if payload.notes else req.notes
    if payload.status == DataRequestStatus.COMPLETED.value:
        req.completed_at = datetime.now(UTC)
    record_audit_log(
        db,
        action="admin.data_request_handled",
        resource_type="data_request",
        resource_id=req.id,
        actor_user_id=admin.id,
        actor_role="admin",
        metadata={"status": payload.status},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"id": str(req.id), "status": req.status}


@router.get("/admin/system-health", summary="System health and non-secret launch blockers (admin only)")
def admin_system_health(
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
        db_ok, db_err = True, None
    except SQLAlchemyError as exc:
        db_ok, db_err = False, type(exc).__name__
    outbox_counts = {
        "pending": db.scalar(
            select(func.count()).select_from(OutboxEvent).where(OutboxEvent.status == OutboxStatus.PENDING.value)
        )
        or 0,
        "delivered": db.scalar(
            select(func.count()).select_from(OutboxEvent).where(OutboxEvent.status == OutboxStatus.DELIVERED.value)
        )
        or 0,
        "failed": db.scalar(
            select(func.count()).select_from(OutboxEvent).where(OutboxEvent.status == OutboxStatus.FAILED.value)
        )
        or 0,
    }
    return {
        "timestamp": datetime.now(UTC).isoformat(),
        "environment": settings.app_env,
        "database": {"status": "ok" if db_ok else "unavailable", "error": db_err},
        "outbox": outbox_counts,
        "integrations": get_integration_statuses(),
        "email_provider": settings.email_provider,
        "fabric_export_enabled": settings.fabric_export_enabled,
        "launch_gates": {
            "legal_privacy_policy_approved": settings.legal_privacy_policy_approved,
            "legal_terms_approved": settings.legal_terms_approved,
            "custom_domain_verified": settings.custom_domain_verified,
            "tls_certificate_verified": settings.tls_certificate_verified,
            "favicon_approved_asset_installed": settings.favicon_approved_asset_installed,
            "attribution_requirements_verified": settings.attribution_requirements_verified,
            "data_retention_policy_approved": settings.data_retention_policy_approved,
            "session_cookie_secure": settings.session_cookie_secure,
            "legal_entity_configured": bool(settings.legal_entity_name),
            "legal_contact_configured": bool(settings.legal_contact_email),
            "legal_jurisdiction_configured": bool(settings.legal_jurisdiction),
        },
    }
