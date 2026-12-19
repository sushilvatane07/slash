from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import UserRole
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.schemas.campaigns import (
    CampaignCreateRequest,
    CampaignDetailResponse,
    CampaignStatusTransitionRequest,
    CampaignSummaryResponse,
    CampaignUpdateRequest,
)
from app.schemas.common import PaginatedResponse
from app.services.campaign_service import (
    create_draft_campaign,
    get_agency_campaign,
    get_public_campaign_by_slug,
    list_agency_campaigns,
    list_public_campaigns,
    transition_campaign_status,
    update_agency_campaign,
)

public_router = APIRouter(prefix="/campaigns", tags=["campaigns"])
agency_router = APIRouter(prefix="/agency/campaigns", tags=["agency-campaigns"])


@public_router.get(
    "",
    response_model=PaginatedResponse[CampaignSummaryResponse],
    summary="Discover published campaigns from verified agencies",
)
def discover_campaigns(
    q: str | None = Query(default=None, max_length=120),
    platform: str | None = Query(default=None),
    category: str | None = Query(default=None),
    compensation_type: str | None = Query(default=None),
    deadline_before: datetime | None = Query(default=None),
    deadline_after: datetime | None = Query(default=None),
    sort: Literal["newest", "deadline_asc", "deadline_desc", "compensation_desc"] = Query(
        default="newest"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CampaignSummaryResponse]:
    return list_public_campaigns(
        db,
        q=q,
        platform=platform,
        category=category,
        compensation_type=compensation_type,
        deadline_before=deadline_before,
        deadline_after=deadline_after,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@public_router.get(
    "/{slug}",
    response_model=CampaignDetailResponse,
    summary="Get public campaign detail by slug",
)
def public_campaign_detail(slug: str, db: Session = Depends(get_db)) -> CampaignDetailResponse:
    return get_public_campaign_by_slug(db, slug)


@agency_router.get(
    "",
    response_model=PaginatedResponse[CampaignSummaryResponse],
    summary="List campaigns belonging to the authenticated agency",
)
def agency_list(
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CampaignSummaryResponse]:
    return list_agency_campaigns(
        db,
        organization_ids=current_user.organization_ids,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@agency_router.post(
    "",
    response_model=CampaignDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a draft campaign",
)
def agency_create(
    payload: CampaignCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> CampaignDetailResponse:
    return create_draft_campaign(
        db,
        user_id=current_user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@agency_router.get(
    "/{campaign_id}",
    response_model=CampaignDetailResponse,
    summary="Get agency campaign detail",
)
def agency_detail(
    campaign_id: UUID,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> CampaignDetailResponse:
    return get_agency_campaign(
        db,
        campaign_id=campaign_id,
        organization_ids=current_user.organization_ids,
        is_admin=current_user.role == UserRole.ADMIN,
    )


@agency_router.patch(
    "/{campaign_id}",
    response_model=CampaignDetailResponse,
    summary="Update a campaign belonging to the authenticated agency",
)
def agency_update(
    campaign_id: UUID,
    payload: CampaignUpdateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> CampaignDetailResponse:
    return update_agency_campaign(
        db,
        campaign_id=campaign_id,
        user_id=current_user.id,
        organization_ids=current_user.organization_ids,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@agency_router.post(
    "/{campaign_id}/transition",
    response_model=CampaignDetailResponse,
    summary="Transition campaign status (publishing requires verified agency)",
)
def agency_transition(
    campaign_id: UUID,
    payload: CampaignStatusTransitionRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> CampaignDetailResponse:
    return transition_campaign_status(
        db,
        campaign_id=campaign_id,
        user_id=current_user.id,
        organization_ids=current_user.organization_ids,
        new_status=payload.status,
        ip_address=request.client.host if request.client else None,
    )
