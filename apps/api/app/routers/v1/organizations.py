from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import UserRole
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.schemas.auth import AgencyOnboardingInput, OrganizationSummaryResponse
from app.services.onboarding_service import get_user_organization, submit_agency_onboarding

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get("/me", response_model=OrganizationSummaryResponse, summary="Get own organization")
def get_my_organization(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> OrganizationSummaryResponse:
    org = get_user_organization(db, current_user.id)
    return OrganizationSummaryResponse.model_validate(org, from_attributes=True)


@router.post(
    "/onboarding",
    response_model=OrganizationSummaryResponse,
    summary="Submit agency onboarding details for verification",
)
@router.patch(
    "/me",
    response_model=OrganizationSummaryResponse,
    summary="Update own organization profile",
)
def save_my_organization(
    payload: AgencyOnboardingInput,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> OrganizationSummaryResponse:
    org = submit_agency_onboarding(
        db,
        user_id=current_user.id,
        role=current_user.role.value,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )
    return OrganizationSummaryResponse.model_validate(org, from_attributes=True)
