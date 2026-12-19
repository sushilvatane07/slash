from datetime import UTC, datetime
from math import ceil
from uuid import UUID

from fastapi import status
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.analytics import VideoMetricSnapshot
from app.models.campaigns import Campaign, CampaignApplication, CampaignMember
from app.models.enums import (
    AgencyVerificationStatus,
    CampaignStatus,
    NotificationChannel,
    UserStatus,
)
from app.models.identity import (
    Organization,
    OrganizationCreatorBan,
    OrganizationMembership,
    User,
)
from app.models.platform import Notification
from app.models.submissions import SubmissionReview, SubmissionVersion, VideoSubmission
from app.schemas.auth import OrganizationSummaryResponse
from app.schemas.campaigns import AgencyVerificationDecisionRequest
from app.schemas.common import PaginatedResponse
from app.services.audit import enqueue_outbox_event, record_audit_log


def list_agencies(
    db: Session,
    *,
    verification_status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[OrganizationSummaryResponse]:
    stmt = select(Organization)
    count_stmt = select(func.count()).select_from(Organization)
    if verification_status:
        stmt = stmt.where(Organization.verification_status == verification_status)
        count_stmt = count_stmt.where(Organization.verification_status == verification_status)

    total = db.scalar(count_stmt) or 0
    rows = db.scalars(
        stmt.order_by(Organization.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [OrganizationSummaryResponse.model_validate(org, from_attributes=True) for org in rows]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def get_agency_by_id(db: Session, org_id: UUID) -> Organization:
    org = db.get(Organization, org_id)
    if org is None:
        raise AppError(
            code="organization_not_found",
            message="Organization not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return org


def decide_agency_verification(
    db: Session,
    *,
    org_id: UUID,
    admin_user_id: UUID,
    payload: AgencyVerificationDecisionRequest,
    ip_address: str | None = None,
) -> Organization:
    org = get_agency_by_id(db, org_id)
    previous_status = org.verification_status
    now = datetime.now(UTC)

    org.verification_status = payload.status
    org.verified_by = admin_user_id
    org.verified_at = now if payload.status == AgencyVerificationStatus.VERIFIED.value else None
    org.verification_comment = payload.comment.strip() if payload.comment else None

    if payload.status == AgencyVerificationStatus.SUSPENDED.value:
        db.execute(
            update(Campaign)
            .where(
                Campaign.organization_id == org.id,
                Campaign.status.in_((CampaignStatus.PUBLISHED.value, CampaignStatus.ACTIVE.value)),
            )
            .values(status=CampaignStatus.PAUSED.value)
        )

    # Notify organization owners inside the same transaction (deduplicated)
    owner_ids = db.scalars(
        select(OrganizationMembership.user_id).where(
            OrganizationMembership.organization_id == org.id
        )
    ).all()
    for owner_id in owner_ids:
        dedup_key = f"agency_verification:{org.id}:{payload.status}:{now.isoformat()}"
        db.add(
            Notification(
                recipient_user_id=owner_id,
                event_type="agency.verification_result",
                deduplication_key=dedup_key,
                channel=NotificationChannel.IN_APP.value,
                title=f"Agency verification status: {payload.status}",
                body=org.verification_comment
                or f"Your organization verification status changed from {previous_status} to {payload.status}.",
                payload={"organization_id": str(org.id), "status": payload.status},
            )
        )

    record_audit_log(
        db,
        action="admin.agency_verification_decision",
        resource_type="organization",
        resource_id=org.id,
        actor_user_id=admin_user_id,
        actor_role="admin",
        organization_id=org.id,
        metadata={
            "previous_status": previous_status,
            "new_status": payload.status,
            "has_comment": bool(org.verification_comment),
        },
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="organization",
        aggregate_id=org.id,
        event_type="organization.verification_updated",
        payload={
            "organization_id": str(org.id),
            "previous_status": previous_status,
            "new_status": payload.status,
        },
    )
    db.commit()
    db.refresh(org)
    return org


def ban_agency(
    db: Session,
    *,
    org_id: UUID,
    admin_user_id: UUID,
    reason: str,
    disable_member_accounts: bool = True,
    ip_address: str | None = None,
) -> dict:
    org = get_agency_by_id(db, org_id)
    now = datetime.now(UTC)
    org.verification_status = AgencyVerificationStatus.SUSPENDED.value
    org.verified_by = admin_user_id
    org.verified_at = None
    org.verification_comment = reason.strip()

    paused_result = db.execute(
        update(Campaign)
        .where(
            Campaign.organization_id == org.id,
            Campaign.status.in_((CampaignStatus.PUBLISHED.value, CampaignStatus.ACTIVE.value)),
        )
        .values(status=CampaignStatus.PAUSED.value)
    )
    member_user_ids = list(
        db.scalars(
            select(OrganizationMembership.user_id).where(
                OrganizationMembership.organization_id == org.id
            )
        ).all()
    )
    disabled_count = 0
    if disable_member_accounts and member_user_ids:
        res = db.execute(
            update(User)
            .where(User.id.in_(member_user_ids), User.role != "admin")
            .values(status=UserStatus.DISABLED.value)
        )
        disabled_count = res.rowcount or 0

    record_audit_log(
        db,
        action="admin.agency_banned",
        resource_type="organization",
        resource_id=org.id,
        actor_user_id=admin_user_id,
        actor_role="admin",
        organization_id=org.id,
        metadata={
            "reason": reason.strip(),
            "campaigns_paused": paused_result.rowcount or 0,
            "members_disabled": disabled_count,
            "banned_at": now.isoformat(),
        },
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="organization",
        aggregate_id=org.id,
        event_type="organization.banned",
        payload={"organization_id": str(org.id), "campaigns_paused": paused_result.rowcount or 0},
    )
    db.commit()
    return {
        "id": str(org.id),
        "verification_status": org.verification_status,
        "campaigns_paused": paused_result.rowcount or 0,
        "members_disabled": disabled_count,
    }


def remove_agency(
    db: Session,
    *,
    org_id: UUID,
    admin_user_id: UUID,
    reason: str | None = None,
    ip_address: str | None = None,
) -> dict:
    """Atomically remove an agency and all organization-scoped dependent records."""
    org = get_agency_by_id(db, org_id)
    org_name = org.legal_name

    sub_ids = list(
        db.scalars(
            select(VideoSubmission.id).where(VideoSubmission.organization_id == org.id)
        ).all()
    )
    if sub_ids:
        db.execute(delete(VideoMetricSnapshot).where(VideoMetricSnapshot.submission_id.in_(sub_ids)))
        db.execute(delete(SubmissionReview).where(SubmissionReview.submission_id.in_(sub_ids)))
        db.execute(delete(SubmissionVersion).where(SubmissionVersion.submission_id.in_(sub_ids)))
        db.execute(delete(VideoSubmission).where(VideoSubmission.id.in_(sub_ids)))

    db.execute(delete(CampaignMember).where(CampaignMember.organization_id == org.id))
    db.execute(delete(CampaignApplication).where(CampaignApplication.organization_id == org.id))
    db.execute(delete(Campaign).where(Campaign.organization_id == org.id))
    db.execute(delete(OrganizationCreatorBan).where(OrganizationCreatorBan.organization_id == org.id))
    db.execute(delete(OrganizationMembership).where(OrganizationMembership.organization_id == org.id))
    db.delete(org)

    record_audit_log(
        db,
        action="admin.agency_removed",
        resource_type="organization",
        resource_id=org_id,
        actor_user_id=admin_user_id,
        actor_role="admin",
        metadata={"legal_name": org_name, "reason": reason, "submissions_removed": len(sub_ids)},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="organization",
        aggregate_id=org_id,
        event_type="organization.removed",
        payload={"organization_id": str(org_id)},
    )
    db.commit()
    return {"deleted": True, "id": str(org_id), "legal_name": org_name}
