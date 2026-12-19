from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.campaigns import Campaign, CampaignApplication, CampaignMember
from app.models.enums import SubmissionStatus, UserRole
from app.models.submissions import VideoSubmission
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.services.dashboard_service import _latest_approved_views

router = APIRouter(prefix="/agency/analytics", tags=["agency-analytics"])


@router.get("", summary="Organization-scoped campaign analytics breakdown")
def agency_analytics(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.AGENCY)),
    db: Session = Depends(get_db),
) -> dict:
    now = datetime.now(UTC)
    if not current_user.organization_ids:
        return {"generated_at": now.isoformat(), "campaigns": []}

    campaigns = db.scalars(
        select(Campaign)
        .where(Campaign.organization_id.in_(current_user.organization_ids))
        .order_by(Campaign.created_at.desc())
    ).all()

    items: list[dict] = []
    for c in campaigns:
        app_count = (
            db.scalar(
                select(func.count())
                .select_from(CampaignApplication)
                .where(CampaignApplication.campaign_id == c.id)
            )
            or 0
        )
        accepted_count = (
            db.scalar(
                select(func.count())
                .select_from(CampaignMember)
                .where(CampaignMember.campaign_id == c.id)
            )
            or 0
        )
        sub_count = (
            db.scalar(
                select(func.count())
                .select_from(VideoSubmission)
                .where(VideoSubmission.campaign_id == c.id)
            )
            or 0
        )
        approved_ids: list[UUID] = list(
            db.scalars(
                select(VideoSubmission.id).where(
                    VideoSubmission.campaign_id == c.id,
                    VideoSubmission.status == SubmissionStatus.APPROVED.value,
                )
            ).all()
        )
        latest_views, _tracked_count, views_freshness = _latest_approved_views(
            db, submission_ids=approved_ids
        )
        items.append(
            {
                "campaign_id": str(c.id),
                "title": c.title,
                "platform": c.platform,
                "status": c.status,
                "applications": app_count,
                "accepted_creators": accepted_count,
                "submissions": sub_count,
                "approved_submissions": len(approved_ids),
                "current_approved_views": latest_views,
                "views_freshness": views_freshness.isoformat() if views_freshness else None,
                "views_status": "ok" if latest_views is not None else "unavailable",
            }
        )
    return {
        "generated_at": now.isoformat(),
        "data_note": "Current approved views sum only the latest valid api_verified or admin_verified snapshot per approved video. Missing values remain null.",
        "campaigns": items,
    }
