"""Tenant-scoped creator removal and ban endpoints for verified agencies.

Important security rule:
- An agency can ONLY remove or ban a creator within its OWN organization.
- It can NEVER disable a creator's global SLASH account or affect other agencies.
"""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.campaigns import CampaignApplication, CampaignMember
from app.models.enums import (
    ApplicationStatus,
    CampaignMemberStatus,
    NotificationChannel,
    UserRole,
)
from app.models.identity import CreatorProfile, OrganizationCreatorBan
from app.models.platform import Notification
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.services.audit import enqueue_outbox_event, record_audit_log
from app.services.onboarding_service import get_user_organization

router = APIRouter(prefix="/agency", tags=["agency-moderation"])


class CreatorBanRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=2000)


@router.delete(
    "/participants/{member_id}",
    summary="Remove a creator from one of this agency's campaigns",
)
def remove_participant(
    member_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> dict:
    member = db.get(CampaignMember, member_id)
    if member is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Participant not found")
    if member.organization_id not in current_user.organization_ids:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    member.status = CampaignMemberStatus.REMOVED.value
    now = datetime.now(UTC)
    db.add(
        Notification(
            recipient_user_id=member.creator_user_id,
            event_type="participation.removed",
            deduplication_key=f"participant_removed:{member.id}:{now.isoformat()}",
            channel=NotificationChannel.IN_APP.value,
            title="Removed from campaign",
            body="Your participation in a campaign was removed by the owning agency.",
            payload={"campaign_id": str(member.campaign_id), "member_id": str(member.id)},
        )
    )
    record_audit_log(
        db,
        action="agency.participant_removed",
        resource_type="campaign_member",
        resource_id=member.id,
        actor_user_id=current_user.id,
        actor_role="agency",
        organization_id=member.organization_id,
        ip_address=request.client.host if request.client else None,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="campaign_member",
        aggregate_id=member.id,
        event_type="participation.removed",
        payload={
            "campaign_id": str(member.campaign_id),
            "organization_id": str(member.organization_id),
            "creator_user_id": str(member.creator_user_id),
        },
    )
    db.commit()
    return {"id": str(member.id), "status": member.status}


@router.get("/bans", summary="List creators banned by this agency")
def list_agency_bans(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> list[dict]:
    if not current_user.organization_ids:
        return []
    rows = db.execute(
        select(OrganizationCreatorBan, CreatorProfile.display_name)
        .outerjoin(
            CreatorProfile, CreatorProfile.user_id == OrganizationCreatorBan.creator_user_id
        )
        .where(OrganizationCreatorBan.organization_id.in_(current_user.organization_ids))
        .order_by(OrganizationCreatorBan.created_at.desc())
    ).all()
    return [
        {
            "id": str(b.id),
            "creator_user_id": str(b.creator_user_id),
            "creator_display_name": name,
            "reason": b.reason,
            "created_at": b.created_at.isoformat(),
        }
        for b, name in rows
    ]


@router.post(
    "/creators/{creator_user_id}/ban",
    status_code=status.HTTP_201_CREATED,
    summary="Ban a creator from applying to or participating in THIS agency's campaigns",
)
def ban_creator_from_agency(
    creator_user_id: UUID,
    payload: CreatorBanRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> dict:
    org = get_user_organization(db, current_user.id)
    now = datetime.now(UTC)

    ban = OrganizationCreatorBan(
        organization_id=org.id,
        creator_user_id=creator_user_id,
        banned_by=current_user.id,
        reason=payload.reason.strip(),
        created_at=now,
    )
    db.add(ban)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This creator is already banned by your organization",
        )

    # Remove active participations inside THIS agency only
    removed = db.execute(
        update(CampaignMember)
        .where(
            CampaignMember.organization_id == org.id,
            CampaignMember.creator_user_id == creator_user_id,
            CampaignMember.status == CampaignMemberStatus.ACTIVE.value,
        )
        .values(status=CampaignMemberStatus.REMOVED.value)
    )
    # Reject pending applications inside THIS agency only
    rejected_apps = db.execute(
        update(CampaignApplication)
        .where(
            CampaignApplication.organization_id == org.id,
            CampaignApplication.creator_user_id == creator_user_id,
            CampaignApplication.status == ApplicationStatus.PENDING.value,
        )
        .values(
            status=ApplicationStatus.REJECTED.value,
            reviewed_at=now,
            reviewed_by=current_user.id,
            decision_comment="Creator removed/banned by agency.",
        )
    )

    db.add(
        Notification(
            recipient_user_id=creator_user_id,
            event_type="agency.creator_banned",
            deduplication_key=f"agency_ban:{org.id}:{creator_user_id}:{now.isoformat()}",
            channel=NotificationChannel.IN_APP.value,
            title=f"Restricted by {org.legal_name}",
            body=payload.reason.strip(),
            payload={"organization_id": str(org.id)},
        )
    )
    record_audit_log(
        db,
        action="agency.creator_banned",
        resource_type="organization_creator_ban",
        resource_id=ban.id,
        actor_user_id=current_user.id,
        actor_role="agency",
        organization_id=org.id,
        metadata={
            "creator_user_id": str(creator_user_id),
            "participations_removed": removed.rowcount or 0,
            "applications_rejected": rejected_apps.rowcount or 0,
        },
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {
        "id": str(ban.id),
        "organization_id": str(org.id),
        "creator_user_id": str(creator_user_id),
        "reason": ban.reason,
        "participations_removed": removed.rowcount or 0,
        "applications_rejected": rejected_apps.rowcount or 0,
    }


@router.delete(
    "/creators/{creator_user_id}/ban",
    summary="Lift a creator ban inside THIS agency",
)
def unban_creator_from_agency(
    creator_user_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> dict:
    org = get_user_organization(db, current_user.id)
    ban = db.scalar(
        select(OrganizationCreatorBan).where(
            OrganizationCreatorBan.organization_id == org.id,
            OrganizationCreatorBan.creator_user_id == creator_user_id,
        )
    )
    if ban is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ban record not found")
    db.delete(ban)
    record_audit_log(
        db,
        action="agency.creator_unbanned",
        resource_type="organization_creator_ban",
        resource_id=ban.id,
        actor_user_id=current_user.id,
        actor_role="agency",
        organization_id=org.id,
        metadata={"creator_user_id": str(creator_user_id)},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"unbanned": True, "creator_user_id": str(creator_user_id)}
