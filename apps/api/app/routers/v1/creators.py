from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import UserRole
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.schemas.auth import CreatorProfileInput, CreatorProfileResponse
from app.services.onboarding_service import get_creator_profile, upsert_creator_profile

router = APIRouter(prefix="/creators", tags=["creators"])


@router.get("/me", response_model=CreatorProfileResponse, summary="Get own creator profile")
def get_my_profile(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> CreatorProfileResponse:
    profile = get_creator_profile(db, current_user.id)
    return CreatorProfileResponse.model_validate(profile, from_attributes=True)


@router.post(
    "/onboarding",
    response_model=CreatorProfileResponse,
    summary="Complete or update creator onboarding profile",
)
@router.patch(
    "/me",
    response_model=CreatorProfileResponse,
    summary="Update own creator profile",
)
def save_my_profile(
    payload: CreatorProfileInput,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> CreatorProfileResponse:
    profile = upsert_creator_profile(
        db,
        user_id=current_user.id,
        role=current_user.role.value,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )
    return CreatorProfileResponse.model_validate(profile, from_attributes=True)
