from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import UserRole
from app.permissions.dependencies import AuthenticatedUser, get_current_user, require_roles
from app.schemas.submissions import (
    SubmissionCreateRequest,
    SubmissionResponse,
    SubmissionResubmitRequest,
    SubmissionReviewRequest,
)
from app.services.submission_service import (
    _load_submission,
    create_submission,
    get_agency_submission,
    get_creator_submission,
    list_agency_submissions,
    list_creator_submissions,
    resubmit_submission,
    review_submission,
)
from app.services.verification_service import sync_submission_ownership_and_stats

creator_router = APIRouter(prefix="/creator/submissions", tags=["creator-submissions"])
agency_router = APIRouter(prefix="/agency/submissions", tags=["agency-submissions"])
sync_router = APIRouter(prefix="/submissions", tags=["submission-stats"])


@sync_router.post(
    "/{submission_id}/sync-stats",
    summary="Check video link ownership and sync views, likes, and comments via approved API",
)
def trigger_submission_stats_sync(
    submission_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    from fastapi import HTTPException

    submission, _campaign = _load_submission(db, submission_id)
    if current_user.role == UserRole.CREATOR and submission.creator_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    if (
        current_user.role == UserRole.AGENCY
        and submission.organization_id not in current_user.organization_ids
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return sync_submission_ownership_and_stats(
        db,
        submission=submission,
        actor_user_id=current_user.id,
        ip_address=request.client.host if request.client else None,
    )


@creator_router.post(
    "",
    response_model=SubmissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a published video URL for an accepted campaign",
)
def creator_submit(
    payload: SubmissionCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> SubmissionResponse:
    return create_submission(
        db,
        creator_user_id=current_user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@creator_router.get("", response_model=list[SubmissionResponse], summary="List own submissions")
def creator_list(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> list[SubmissionResponse]:
    return list_creator_submissions(db, creator_user_id=current_user.id)


@creator_router.get(
    "/{submission_id}",
    response_model=SubmissionResponse,
    summary="Get own submission detail and version/review history",
)
def creator_detail(
    submission_id: UUID,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> SubmissionResponse:
    return get_creator_submission(
        db, submission_id=submission_id, creator_user_id=current_user.id
    )


@creator_router.post(
    "/{submission_id}/resubmit",
    response_model=SubmissionResponse,
    summary="Resubmit a revised video URL after changes requested",
)
def creator_resubmit(
    submission_id: UUID,
    payload: SubmissionResubmitRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> SubmissionResponse:
    return resubmit_submission(
        db,
        submission_id=submission_id,
        creator_user_id=current_user.id,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )


@agency_router.get(
    "",
    response_model=list[SubmissionResponse],
    summary="List submissions for agency's own campaigns",
)
def agency_list(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> list[SubmissionResponse]:
    return list_agency_submissions(
        db,
        organization_ids=current_user.organization_ids,
        status_filter=status_filter,
    )


@agency_router.get(
    "/{submission_id}",
    response_model=SubmissionResponse,
    summary="Get submission detail for agency review",
)
def agency_detail(
    submission_id: UUID,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> SubmissionResponse:
    return get_agency_submission(
        db, submission_id=submission_id, organization_ids=current_user.organization_ids
    )


@agency_router.post(
    "/{submission_id}/review",
    response_model=SubmissionResponse,
    summary="Review submission (under_review, changes_requested, approved, rejected)",
)
def agency_review(
    submission_id: UUID,
    payload: SubmissionReviewRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> SubmissionResponse:
    return review_submission(
        db,
        submission_id=submission_id,
        reviewer_user_id=current_user.id,
        organization_ids=current_user.organization_ids,
        payload=payload,
        ip_address=request.client.host if request.client else None,
    )
