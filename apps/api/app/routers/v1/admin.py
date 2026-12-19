from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import UserRole
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.schemas.auth import OrganizationSummaryResponse
from app.schemas.campaigns import AgencyVerificationDecisionRequest
from app.schemas.common import PaginatedResponse
from app.services.admin_service import (
    ban_agency,
    decide_agency_verification,
    get_agency_by_id,
    list_agencies,
    remove_agency,
)

router = APIRouter(prefix="/admin", tags=["admin"])


class AgencyBanRequest(BaseModel):
    reason: str = Field(min_length=5, max_length=2000)
    disable_member_accounts: bool = True


@router.get(
    "/agencies",
    response_model=PaginatedResponse[OrganizationSummaryResponse],
    summary="List agencies for verification review (admin only)",
)
def admin_list_agencies(
    verification_status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> PaginatedResponse[OrganizationSummaryResponse]:
    return list_agencies(
        db,
        verification_status=verification_status,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/agencies/{org_id}",
    response_model=OrganizationSummaryResponse,
    summary="Get agency verification detail (admin only)",
)
def admin_get_agency(
    org_id: UUID,
    _admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OrganizationSummaryResponse:
    org = get_agency_by_id(db, org_id)
    return OrganizationSummaryResponse.model_validate(org, from_attributes=True)


@router.post(
    "/agencies/{org_id}/decision",
    response_model=OrganizationSummaryResponse,
    summary="Verify, reject, or suspend an agency (admin only)",
)
def admin_decide_agency(
    org_id: UUID,
    payload: AgencyVerificationDecisionRequest,
    request: Request,
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> OrganizationSummaryResponse:
    org = decide_agency_verification(
        db,
        org_id=org_id,
        admin_user_id=admin.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )
    return OrganizationSummaryResponse.model_validate(org, from_attributes=True)


@router.post(
    "/agencies/{org_id}/ban",
    summary="Ban an agency, pause all active campaigns, and optionally disable member accounts",
)
def admin_ban_agency(
    org_id: UUID,
    payload: AgencyBanRequest,
    request: Request,
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    return ban_agency(
        db,
        org_id=org_id,
        admin_user_id=admin.id,
        reason=payload.reason,
        disable_member_accounts=payload.disable_member_accounts,
        ip_address=request.client.host if request.client else None,
    )


@router.delete(
    "/agencies/{org_id}",
    summary="Permanently remove an agency and all of its campaigns and records (admin only)",
)
def admin_remove_agency(
    org_id: UUID,
    request: Request,
    reason: str | None = Query(default=None, max_length=1000),
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    return remove_agency(
        db,
        org_id=org_id,
        admin_user_id=admin.id,
        reason=reason,
        ip_address=request.client.host if request.client else None,
    )
