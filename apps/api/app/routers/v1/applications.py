from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import UserRole
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.schemas.applications import (
    ApplicationCreateRequest,
    ApplicationDecisionRequest,
    ApplicationResponse,
    CampaignMemberResponse,
)
from app.schemas.common import PaginatedResponse
from app.services.application_service import (
    apply_to_campaign,
    decide_application,
    get_agency_application,
    list_agency_applications,
    list_agency_participants,
    list_creator_active_campaigns,
    list_creator_applications,
    withdraw_application,
)

creator_router = APIRouter(tags=["creator-applications"])
agency_router = APIRouter(prefix="/agency", tags=["agency-applications"])


@creator_router.post(
    "/campaigns/{campaign_id}/applications",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Apply to a published campaign (creator only)",
)
def creator_apply(
    campaign_id: UUID,
    payload: ApplicationCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    return apply_to_campaign(
        db,
        campaign_id=campaign_id,
        creator_user_id=current_user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@creator_router.get(
    "/creator/applications",
    response_model=PaginatedResponse[ApplicationResponse],
    summary="List own campaign applications",
)
def creator_list_applications(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ApplicationResponse]:
    return list_creator_applications(
        db, creator_user_id=current_user.id, page=page, page_size=page_size
    )


@creator_router.post(
    "/creator/applications/{application_id}/withdraw",
    response_model=ApplicationResponse,
    summary="Withdraw a pending application",
)
def creator_withdraw(
    application_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    return withdraw_application(
        db,
        application_id=application_id,
        creator_user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
    )


@creator_router.get(
    "/creator/active-campaigns",
    response_model=list[CampaignMemberResponse],
    summary="List accepted campaign participations",
)
def creator_active_campaigns(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> list[CampaignMemberResponse]:
    return list_creator_active_campaigns(db, creator_user_id=current_user.id)


@agency_router.get(
    "/applications",
    response_model=PaginatedResponse[ApplicationResponse],
    summary="List applications for agency's own campaigns",
)
def agency_list_applications(
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ApplicationResponse]:
    return list_agency_applications(
        db,
        organization_ids=current_user.organization_ids,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@agency_router.get(
    "/applications/{application_id}",
    response_model=ApplicationResponse,
    summary="Get application detail for agency's own campaign",
)
def agency_get_application(
    application_id: UUID,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    return get_agency_application(
        db,
        application_id=application_id,
        organization_ids=current_user.organization_ids,
    )


@agency_router.post(
    "/applications/{application_id}/decision",
    response_model=ApplicationResponse,
    summary="Accept or reject an application transactionally",
)
def agency_decide_application(
    application_id: UUID,
    payload: ApplicationDecisionRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> ApplicationResponse:
    return decide_application(
        db,
        application_id=application_id,
        reviewer_user_id=current_user.id,
        organization_ids=current_user.organization_ids,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@agency_router.get(
    "/participants",
    response_model=list[CampaignMemberResponse],
    summary="List accepted creators participating in agency campaigns",
)
def agency_participants(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> list[CampaignMemberResponse]:
    return list_agency_participants(db, organization_ids=current_user.organization_ids)
