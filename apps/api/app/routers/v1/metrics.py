from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.integrations.social.adapters import get_integration_statuses
from app.models.enums import UserRole
from app.models.submissions import VideoSubmission
from app.permissions.dependencies import AuthenticatedUser, get_current_user
from app.services.growth_engine import get_submission_metrics_summary

router = APIRouter(tags=["metrics-and-integrations"])


@router.get("/integrations/status", summary="Status of authorized social platform adapters")
def integration_statuses() -> dict:
    return {
        "providers": get_integration_statuses(),
        "scraping_prohibited": True,
    }


@router.get(
    "/metrics/submissions/{submission_id}",
    summary="Get authorized historical metric summary for a submission",
)
def submission_metrics(
    submission_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    submission = db.get(VideoSubmission, submission_id)
    if submission is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
    if current_user.role == UserRole.CREATOR and submission.creator_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    if (
        current_user.role == UserRole.AGENCY
        and submission.organization_id not in current_user.organization_ids
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return get_submission_metrics_summary(db, submission_id=submission_id)
