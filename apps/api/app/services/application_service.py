from datetime import UTC, datetime
from math import ceil
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.campaigns import Campaign, CampaignApplication, CampaignMember
from app.models.enums import (
    AgencyVerificationStatus,
    ApplicationStatus,
    CampaignMemberStatus,
    CampaignStatus,
    NotificationChannel,
)
from app.models.identity import (
    CreatorProfile,
    Organization,
    OrganizationCreatorBan,
    OrganizationMembership,
)
from app.models.platform import Notification
from app.schemas.applications import (
    ApplicationCreateRequest,
    ApplicationDecisionRequest,
    ApplicationResponse,
    CampaignMemberResponse,
)
from app.schemas.common import PaginatedResponse
from app.services.audit import enqueue_outbox_event, record_audit_log


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _ensure_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _to_application_response(
    app_row: CampaignApplication,
    campaign: Campaign,
    creator_name: str | None,
) -> ApplicationResponse:
    return ApplicationResponse(
        id=app_row.id,
        campaign_id=app_row.campaign_id,
        campaign_title=campaign.title,
        campaign_slug=campaign.slug,
        organization_id=app_row.organization_id,
        creator_user_id=app_row.creator_user_id,
        creator_display_name=creator_name,
        message=app_row.message,
        status=app_row.status,
        applied_at=app_row.applied_at,
        reviewed_at=app_row.reviewed_at,
        reviewed_by=app_row.reviewed_by,
        decision_comment=app_row.decision_comment,
    )


def apply_to_campaign(
    db: Session,
    *,
    campaign_id: UUID,
    creator_user_id: UUID,
    payload: ApplicationCreateRequest,
    ip_address: str | None = None,
) -> ApplicationResponse:
    row = db.execute(
        select(Campaign, Organization)
        .join(Organization, Organization.id == Campaign.organization_id)
        .where(Campaign.id == campaign_id)
    ).first()
    if row is None:
        raise AppError(
            code="campaign_not_found",
            message="Campaign not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    campaign, org = row
    if (
        campaign.status not in (CampaignStatus.PUBLISHED.value, CampaignStatus.ACTIVE.value)
        or org.verification_status != AgencyVerificationStatus.VERIFIED.value
    ):
        raise AppError(
            code="campaign_not_accepting_applications",
            message="This campaign is not accepting applications",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = _utc_now()
    if _ensure_utc(campaign.application_deadline) < now:
        raise AppError(
            code="application_deadline_passed",
            message="The application deadline for this campaign has passed",
            status_code=status.HTTP_409_CONFLICT,
        )

    existing_ban = db.scalar(
        select(OrganizationCreatorBan.id).where(
            OrganizationCreatorBan.organization_id == org.id,
            OrganizationCreatorBan.creator_user_id == creator_user_id,
        )
    )
    if existing_ban is not None:
        raise AppError(
            code="creator_banned_by_agency",
            message="You are restricted from applying to this agency's campaigns",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    existing = db.scalar(
        select(CampaignApplication).where(
            CampaignApplication.campaign_id == campaign.id,
            CampaignApplication.creator_user_id == creator_user_id,
        )
    )
    if existing is not None:
        raise AppError(
            code="duplicate_application",
            message="You have already applied to this campaign",
            status_code=status.HTTP_409_CONFLICT,
        )

    application = CampaignApplication(
        campaign_id=campaign.id,
        organization_id=org.id,
        creator_user_id=creator_user_id,
        message=payload.message.strip(),
        status=ApplicationStatus.PENDING.value,
        applied_at=now,
    )
    db.add(application)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError(
            code="duplicate_application",
            message="You have already applied to this campaign",
            status_code=status.HTTP_409_CONFLICT,
        )

    # Notify agency owners
    owner_ids = db.scalars(
        select(OrganizationMembership.user_id).where(
            OrganizationMembership.organization_id == org.id
        )
    ).all()
    for owner_id in owner_ids:
        db.add(
            Notification(
                recipient_user_id=owner_id,
                event_type="application.submitted",
                deduplication_key=f"application_submitted:{application.id}:{owner_id}",
                channel=NotificationChannel.IN_APP.value,
                title=f"New application for {campaign.title}",
                body="A creator submitted a new campaign application for review.",
                payload={"application_id": str(application.id), "campaign_id": str(campaign.id)},
            )
        )

    record_audit_log(
        db,
        action="application.created",
        resource_type="campaign_application",
        resource_id=application.id,
        actor_user_id=creator_user_id,
        actor_role="creator",
        organization_id=org.id,
        metadata={"campaign_id": str(campaign.id)},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="campaign_application",
        aggregate_id=application.id,
        event_type="application.created",
        payload={
            "application_id": str(application.id),
            "campaign_id": str(campaign.id),
            "organization_id": str(org.id),
            "creator_user_id": str(creator_user_id),
            "status": application.status,
        },
    )
    db.commit()
    db.refresh(application)

    creator_profile = db.scalar(
        select(CreatorProfile).where(CreatorProfile.user_id == creator_user_id)
    )
    return _to_application_response(
        application, campaign, creator_profile.display_name if creator_profile else None
    )


def withdraw_application(
    db: Session,
    *,
    application_id: UUID,
    creator_user_id: UUID,
    ip_address: str | None = None,
) -> ApplicationResponse:
    row = db.execute(
        select(CampaignApplication, Campaign)
        .join(Campaign, Campaign.id == CampaignApplication.campaign_id)
        .where(CampaignApplication.id == application_id)
    ).first()
    if row is None:
        raise AppError(
            code="application_not_found",
            message="Application not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    application, campaign = row
    if application.creator_user_id != creator_user_id:
        raise AppError(
            code="forbidden",
            message="You cannot withdraw another creator's application",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if application.status != ApplicationStatus.PENDING.value:
        raise AppError(
            code="cannot_withdraw",
            message="Only pending applications can be withdrawn",
            status_code=status.HTTP_409_CONFLICT,
        )

    application.status = ApplicationStatus.WITHDRAWN.value
    record_audit_log(
        db,
        action="application.withdrawn",
        resource_type="campaign_application",
        resource_id=application.id,
        actor_user_id=creator_user_id,
        actor_role="creator",
        organization_id=application.organization_id,
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="campaign_application",
        aggregate_id=application.id,
        event_type="application.withdrawn",
        payload={
            "application_id": str(application.id),
            "campaign_id": str(campaign.id),
            "organization_id": str(application.organization_id),
            "status": application.status,
        },
    )
    db.commit()
    db.refresh(application)
    return _to_application_response(application, campaign, None)


def list_creator_applications(
    db: Session,
    *,
    creator_user_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[ApplicationResponse]:
    base = select(CampaignApplication).where(
        CampaignApplication.creator_user_id == creator_user_id
    )
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.execute(
        select(CampaignApplication, Campaign)
        .join(Campaign, Campaign.id == CampaignApplication.campaign_id)
        .where(CampaignApplication.creator_user_id == creator_user_id)
        .order_by(CampaignApplication.applied_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [_to_application_response(app_row, camp, None) for app_row, camp in rows]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def list_agency_applications(
    db: Session,
    *,
    organization_ids: tuple[UUID, ...],
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[ApplicationResponse]:
    if not organization_ids:
        return PaginatedResponse(items=[], total=0, page=page, page_size=page_size, total_pages=0)

    filters = [CampaignApplication.organization_id.in_(organization_ids)]
    if status_filter:
        filters.append(CampaignApplication.status == status_filter)

    total = (
        db.scalar(select(func.count()).select_from(CampaignApplication).where(*filters)) or 0
    )
    rows = db.execute(
        select(CampaignApplication, Campaign, CreatorProfile.display_name)
        .join(Campaign, Campaign.id == CampaignApplication.campaign_id)
        .outerjoin(CreatorProfile, CreatorProfile.user_id == CampaignApplication.creator_user_id)
        .where(*filters)
        .order_by(CampaignApplication.applied_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedResponse(
        items=[_to_application_response(a, c, name) for a, c, name in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def get_agency_application(
    db: Session,
    *,
    application_id: UUID,
    organization_ids: tuple[UUID, ...],
) -> ApplicationResponse:
    row = db.execute(
        select(CampaignApplication, Campaign, CreatorProfile.display_name)
        .join(Campaign, Campaign.id == CampaignApplication.campaign_id)
        .outerjoin(CreatorProfile, CreatorProfile.user_id == CampaignApplication.creator_user_id)
        .where(CampaignApplication.id == application_id)
    ).first()
    if row is None:
        raise AppError(
            code="application_not_found",
            message="Application not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    application, campaign, creator_name = row
    if application.organization_id not in organization_ids:
        raise AppError(
            code="forbidden",
            message="You do not have access to this application",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return _to_application_response(application, campaign, creator_name)


def decide_application(
    db: Session,
    *,
    application_id: UUID,
    reviewer_user_id: UUID,
    organization_ids: tuple[UUID, ...],
    payload: ApplicationDecisionRequest,
    ip_address: str | None = None,
) -> ApplicationResponse:
    row = db.execute(
        select(CampaignApplication, Campaign, Organization)
        .join(Campaign, Campaign.id == CampaignApplication.campaign_id)
        .join(Organization, Organization.id == CampaignApplication.organization_id)
        .where(CampaignApplication.id == application_id)
    ).first()
    if row is None:
        raise AppError(
            code="application_not_found",
            message="Application not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    application, campaign, org = row
    if application.organization_id not in organization_ids:
        raise AppError(
            code="forbidden",
            message="Only the campaign-owning agency can review this application",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if org.verification_status != AgencyVerificationStatus.VERIFIED.value:
        raise AppError(
            code="agency_not_verified",
            message="Only verified agencies can decide applications",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if application.status != ApplicationStatus.PENDING.value:
        raise AppError(
            code="application_already_decided",
            message=f"Application is already in status '{application.status}'",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = _utc_now()
    if payload.decision == ApplicationStatus.ACCEPTED.value:
        accepted_count = (
            db.scalar(
                select(func.count())
                .select_from(CampaignMember)
                .where(CampaignMember.campaign_id == campaign.id)
            )
            or 0
        )
        if accepted_count >= campaign.max_creator_slots:
            raise AppError(
                code="campaign_slots_full",
                message="Maximum creator slots for this campaign have been filled",
                status_code=status.HTTP_409_CONFLICT,
            )

    application.status = payload.decision
    application.reviewed_at = now
    application.reviewed_by = reviewer_user_id
    application.decision_comment = (
        payload.decision_comment.strip() if payload.decision_comment else None
    )

    if payload.decision == ApplicationStatus.ACCEPTED.value:
        db.add(
            CampaignMember(
                campaign_id=campaign.id,
                organization_id=org.id,
                creator_user_id=application.creator_user_id,
                application_id=application.id,
                status=CampaignMemberStatus.ACTIVE.value,
                joined_at=now,
            )
        )

    db.add(
        Notification(
            recipient_user_id=application.creator_user_id,
            event_type=f"application.{payload.decision}",
            deduplication_key=f"application_decision:{application.id}:{payload.decision}",
            channel=NotificationChannel.IN_APP.value,
            title=f"Application {payload.decision}: {campaign.title}",
            body=application.decision_comment
            or f"Your application to {campaign.title} was {payload.decision}.",
            payload={"application_id": str(application.id), "campaign_id": str(campaign.id)},
        )
    )
    record_audit_log(
        db,
        action=f"application.{payload.decision}",
        resource_type="campaign_application",
        resource_id=application.id,
        actor_user_id=reviewer_user_id,
        actor_role="agency",
        organization_id=org.id,
        metadata={"campaign_id": str(campaign.id), "decision": payload.decision},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="campaign_application",
        aggregate_id=application.id,
        event_type=f"application.{payload.decision}",
        payload={
            "application_id": str(application.id),
            "campaign_id": str(campaign.id),
            "organization_id": str(org.id),
            "creator_user_id": str(application.creator_user_id),
            "decision": payload.decision,
        },
    )
    db.commit()
    db.refresh(application)

    creator_profile = db.scalar(
        select(CreatorProfile).where(CreatorProfile.user_id == application.creator_user_id)
    )
    return _to_application_response(
        application, campaign, creator_profile.display_name if creator_profile else None
    )


def list_creator_active_campaigns(
    db: Session,
    *,
    creator_user_id: UUID,
) -> list[CampaignMemberResponse]:
    rows = db.execute(
        select(CampaignMember, Campaign, Organization.legal_name)
        .join(Campaign, Campaign.id == CampaignMember.campaign_id)
        .join(Organization, Organization.id == CampaignMember.organization_id)
        .where(CampaignMember.creator_user_id == creator_user_id)
        .order_by(CampaignMember.joined_at.desc())
    ).all()
    return [
        CampaignMemberResponse(
            id=m.id,
            campaign_id=m.campaign_id,
            campaign_title=c.title,
            campaign_slug=c.slug,
            organization_id=m.organization_id,
            organization_name=org_name,
            creator_user_id=m.creator_user_id,
            application_id=m.application_id,
            status=m.status,
            joined_at=m.joined_at,
        )
        for m, c, org_name in rows
    ]


def list_agency_participants(
    db: Session,
    *,
    organization_ids: tuple[UUID, ...],
) -> list[CampaignMemberResponse]:
    if not organization_ids:
        return []
    rows = db.execute(
        select(CampaignMember, Campaign, Organization.legal_name, CreatorProfile.display_name)
        .join(Campaign, Campaign.id == CampaignMember.campaign_id)
        .join(Organization, Organization.id == CampaignMember.organization_id)
        .outerjoin(CreatorProfile, CreatorProfile.user_id == CampaignMember.creator_user_id)
        .where(CampaignMember.organization_id.in_(organization_ids))
        .order_by(CampaignMember.joined_at.desc())
    ).all()
    return [
        CampaignMemberResponse(
            id=m.id,
            campaign_id=m.campaign_id,
            campaign_title=c.title,
            campaign_slug=c.slug,
            organization_id=m.organization_id,
            organization_name=org_name,
            creator_user_id=m.creator_user_id,
            creator_display_name=creator_name,
            application_id=m.application_id,
            status=m.status,
            joined_at=m.joined_at,
        )
        for m, c, org_name, creator_name in rows
    ]
