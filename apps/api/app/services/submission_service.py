from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.models.campaigns import Campaign, CampaignMember
from app.models.enums import (
    AgencyVerificationStatus,
    CampaignMemberStatus,
    NotificationChannel,
    SubmissionStatus,
)
from app.models.identity import Organization, OrganizationMembership
from app.models.platform import Notification
from app.models.submissions import SubmissionReview, SubmissionVersion, VideoSubmission
from app.schemas.submissions import (
    SubmissionCreateRequest,
    SubmissionResponse,
    SubmissionResubmitRequest,
    SubmissionReviewRequest,
    SubmissionReviewResponse,
    SubmissionVersionResponse,
)
from app.services.audit import enqueue_outbox_event, record_audit_log
from app.services.url_validator import validate_and_normalize_video_url
from app.services.verification_service import sync_submission_ownership_and_stats


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _to_response(submission: VideoSubmission, campaign_title: str) -> SubmissionResponse:
    return SubmissionResponse(
        id=submission.id,
        campaign_member_id=submission.campaign_member_id,
        campaign_id=submission.campaign_id,
        campaign_title=campaign_title,
        organization_id=submission.organization_id,
        creator_user_id=submission.creator_user_id,
        platform=submission.platform,
        current_version_number=submission.current_version_number,
        status=submission.status,
        submitted_at=submission.submitted_at,
        updated_at=submission.updated_at,
        owner_channel_id=submission.owner_channel_id,
        ownership_status=submission.ownership_status,
        last_stats_sync_at=submission.last_stats_sync_at,
        last_stats_sync_status=submission.last_stats_sync_status,
        versions=[
            SubmissionVersionResponse.model_validate(v, from_attributes=True)
            for v in submission.versions
        ],
        reviews=[
            SubmissionReviewResponse.model_validate(r, from_attributes=True)
            for r in submission.reviews
        ],
    )


def _load_submission(db: Session, submission_id: UUID) -> tuple[VideoSubmission, Campaign]:
    row = db.execute(
        select(VideoSubmission, Campaign)
        .join(Campaign, Campaign.id == VideoSubmission.campaign_id)
        .options(
            selectinload(VideoSubmission.versions),
            selectinload(VideoSubmission.reviews),
        )
        .where(VideoSubmission.id == submission_id)
    ).first()
    if row is None:
        raise AppError(
            code="submission_not_found",
            message="Submission not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return row[0], row[1]


def create_submission(
    db: Session,
    *,
    creator_user_id: UUID,
    payload: SubmissionCreateRequest,
    ip_address: str | None = None,
) -> SubmissionResponse:
    member_row = db.execute(
        select(CampaignMember, Campaign)
        .join(Campaign, Campaign.id == CampaignMember.campaign_id)
        .where(CampaignMember.id == payload.campaign_member_id)
    ).first()
    if member_row is None:
        raise AppError(
            code="participation_not_found",
            message="Accepted campaign participation record not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    member, campaign = member_row
    if member.creator_user_id != creator_user_id:
        raise AppError(
            code="forbidden",
            message="Only the accepted creator can submit deliverables for this participation",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if member.status != CampaignMemberStatus.ACTIVE.value:
        raise AppError(
            code="participation_inactive",
            message="This campaign participation is no longer active",
            status_code=status.HTTP_409_CONFLICT,
        )

    normalized = validate_and_normalize_video_url(payload.video_url)
    now = _utc_now()

    submission = VideoSubmission(
        campaign_member_id=member.id,
        campaign_id=campaign.id,
        organization_id=member.organization_id,
        creator_user_id=creator_user_id,
        platform=normalized.platform.value,
        current_version_number=1,
        status=SubmissionStatus.SUBMITTED.value,
        submitted_at=now,
    )
    db.add(submission)
    db.flush()

    version = SubmissionVersion(
        submission_id=submission.id,
        version_number=1,
        original_url=normalized.original_url,
        normalized_url=normalized.normalized_url,
        platform_video_id=normalized.platform_video_id,
        notes=payload.notes.strip() if payload.notes else None,
        created_by=creator_user_id,
        created_at=now,
    )
    db.add(version)
    db.flush()

    owner_ids = db.scalars(
        select(OrganizationMembership.user_id).where(
            OrganizationMembership.organization_id == member.organization_id
        )
    ).all()
    for owner_id in owner_ids:
        db.add(
            Notification(
                recipient_user_id=owner_id,
                event_type="submission.received",
                deduplication_key=f"submission_received:{submission.id}:v1:{owner_id}",
                channel=NotificationChannel.IN_APP.value,
                title=f"New submission for {campaign.title}",
                body=f"A {normalized.platform.value} video link was submitted for review.",
                payload={"submission_id": str(submission.id), "version_number": 1},
            )
        )

    record_audit_log(
        db,
        action="submission.created",
        resource_type="video_submission",
        resource_id=submission.id,
        actor_user_id=creator_user_id,
        actor_role="creator",
        organization_id=member.organization_id,
        metadata={"platform": normalized.platform.value, "version_number": 1},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="video_submission",
        aggregate_id=submission.id,
        event_type="submission.created",
        payload={
            "submission_id": str(submission.id),
            "campaign_id": str(campaign.id),
            "organization_id": str(member.organization_id),
            "creator_user_id": str(creator_user_id),
            "platform": normalized.platform.value,
            "platform_video_id": normalized.platform_video_id,
            "version_number": 1,
            "status": submission.status,
        },
    )
    db.commit()

    loaded, loaded_campaign = _load_submission(db, submission.id)
    # Run non-blocking ownership and statistics check using approved API only
    sync_submission_ownership_and_stats(
        db, submission=loaded, actor_user_id=creator_user_id, ip_address=ip_address
    )
    loaded, loaded_campaign = _load_submission(db, submission.id)
    return _to_response(loaded, loaded_campaign.title)


def resubmit_submission(
    db: Session,
    *,
    submission_id: UUID,
    creator_user_id: UUID,
    payload: SubmissionResubmitRequest,
    ip_address: str | None = None,
) -> SubmissionResponse:
    submission, campaign = _load_submission(db, submission_id)
    if submission.creator_user_id != creator_user_id:
        raise AppError(
            code="forbidden",
            message="You cannot resubmit another creator's deliverable",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if submission.status != SubmissionStatus.CHANGES_REQUESTED.value:
        raise AppError(
            code="resubmission_not_allowed",
            message="Resubmission is allowed only when changes have been requested",
            status_code=status.HTTP_409_CONFLICT,
        )

    normalized = validate_and_normalize_video_url(payload.video_url)
    now = _utc_now()
    next_version = submission.current_version_number + 1

    submission.platform = normalized.platform.value
    submission.current_version_number = next_version
    submission.status = SubmissionStatus.SUBMITTED.value

    version = SubmissionVersion(
        submission_id=submission.id,
        version_number=next_version,
        original_url=normalized.original_url,
        normalized_url=normalized.normalized_url,
        platform_video_id=normalized.platform_video_id,
        notes=payload.notes.strip() if payload.notes else None,
        created_by=creator_user_id,
        created_at=now,
    )
    db.add(version)
    db.flush()

    owner_ids = db.scalars(
        select(OrganizationMembership.user_id).where(
            OrganizationMembership.organization_id == submission.organization_id
        )
    ).all()
    for owner_id in owner_ids:
        db.add(
            Notification(
                recipient_user_id=owner_id,
                event_type="submission.resubmitted",
                deduplication_key=f"submission_received:{submission.id}:v{next_version}:{owner_id}",
                channel=NotificationChannel.IN_APP.value,
                title=f"Updated submission (v{next_version}) for {campaign.title}",
                body="The creator submitted a revised video URL for review.",
                payload={"submission_id": str(submission.id), "version_number": next_version},
            )
        )

    record_audit_log(
        db,
        action="submission.resubmitted",
        resource_type="video_submission",
        resource_id=submission.id,
        actor_user_id=creator_user_id,
        actor_role="creator",
        organization_id=submission.organization_id,
        metadata={"platform": normalized.platform.value, "version_number": next_version},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="video_submission",
        aggregate_id=submission.id,
        event_type="submission.resubmitted",
        payload={
            "submission_id": str(submission.id),
            "campaign_id": str(campaign.id),
            "organization_id": str(submission.organization_id),
            "creator_user_id": str(creator_user_id),
            "platform": normalized.platform.value,
            "platform_video_id": normalized.platform_video_id,
            "version_number": next_version,
            "status": submission.status,
        },
    )
    db.commit()

    loaded, loaded_campaign = _load_submission(db, submission.id)
    # Run non-blocking ownership and statistics check using approved API only
    sync_submission_ownership_and_stats(
        db, submission=loaded, actor_user_id=creator_user_id, ip_address=ip_address
    )
    loaded, loaded_campaign = _load_submission(db, submission.id)
    return _to_response(loaded, loaded_campaign.title)


def review_submission(
    db: Session,
    *,
    submission_id: UUID,
    reviewer_user_id: UUID,
    organization_ids: tuple[UUID, ...],
    payload: SubmissionReviewRequest,
    ip_address: str | None = None,
) -> SubmissionResponse:
    submission, campaign = _load_submission(db, submission_id)
    if submission.organization_id not in organization_ids:
        raise AppError(
            code="forbidden",
            message="Only the campaign-owning agency can review this submission",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    org = db.get(Organization, submission.organization_id)
    if org is None or org.verification_status != AgencyVerificationStatus.VERIFIED.value:
        raise AppError(
            code="agency_not_verified",
            message="Only verified agencies can review submissions",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    latest_version = max(submission.versions, key=lambda v: v.version_number)
    previous_status = submission.status
    now = _utc_now()

    submission.status = payload.decision
    review = SubmissionReview(
        submission_id=submission.id,
        submission_version_id=latest_version.id,
        reviewer_user_id=reviewer_user_id,
        previous_status=previous_status,
        new_status=payload.decision,
        comment=payload.comment.strip() if payload.comment else None,
        reviewed_at=now,
    )
    db.add(review)
    db.flush()

    event_name = f"submission.{payload.decision}"
    db.add(
        Notification(
            recipient_user_id=submission.creator_user_id,
            event_type=event_name,
            deduplication_key=f"submission_review:{review.id}:{submission.creator_user_id}",
            channel=NotificationChannel.IN_APP.value,
            title=f"Submission {payload.decision.replace('_', ' ')}: {campaign.title}",
            body=review.comment or f"Your submission status changed to {payload.decision}.",
            payload={
                "submission_id": str(submission.id),
                "version_number": latest_version.version_number,
                "status": payload.decision,
            },
        )
    )
    record_audit_log(
        db,
        action=event_name,
        resource_type="video_submission",
        resource_id=submission.id,
        actor_user_id=reviewer_user_id,
        actor_role="agency",
        organization_id=submission.organization_id,
        metadata={
            "previous_status": previous_status,
            "new_status": payload.decision,
            "version_number": latest_version.version_number,
        },
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="video_submission",
        aggregate_id=submission.id,
        event_type=event_name,
        payload={
            "submission_id": str(submission.id),
            "campaign_id": str(campaign.id),
            "organization_id": str(submission.organization_id),
            "creator_user_id": str(submission.creator_user_id),
            "previous_status": previous_status,
            "new_status": payload.decision,
            "version_number": latest_version.version_number,
        },
    )
    db.commit()

    loaded, loaded_campaign = _load_submission(db, submission.id)
    # Run non-blocking ownership and statistics check using approved API only
    sync_submission_ownership_and_stats(
        db, submission=loaded, actor_user_id=reviewer_user_id, ip_address=ip_address
    )
    loaded, loaded_campaign = _load_submission(db, submission.id)
    return _to_response(loaded, loaded_campaign.title)


def list_creator_submissions(db: Session, *, creator_user_id: UUID) -> list[SubmissionResponse]:
    rows = db.execute(
        select(VideoSubmission, Campaign.title)
        .join(Campaign, Campaign.id == VideoSubmission.campaign_id)
        .options(
            selectinload(VideoSubmission.versions),
            selectinload(VideoSubmission.reviews),
        )
        .where(VideoSubmission.creator_user_id == creator_user_id)
        .order_by(VideoSubmission.updated_at.desc())
    ).all()
    return [_to_response(s, title) for s, title in rows]


def get_creator_submission(
    db: Session, *, submission_id: UUID, creator_user_id: UUID
) -> SubmissionResponse:
    submission, campaign = _load_submission(db, submission_id)
    if submission.creator_user_id != creator_user_id:
        raise AppError(
            code="forbidden",
            message="You do not have access to this submission",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return _to_response(submission, campaign.title)


def list_agency_submissions(
    db: Session,
    *,
    organization_ids: tuple[UUID, ...],
    status_filter: str | None = None,
) -> list[SubmissionResponse]:
    if not organization_ids:
        return []
    filters = [VideoSubmission.organization_id.in_(organization_ids)]
    if status_filter:
        filters.append(VideoSubmission.status == status_filter)
    rows = db.execute(
        select(VideoSubmission, Campaign.title)
        .join(Campaign, Campaign.id == VideoSubmission.campaign_id)
        .options(
            selectinload(VideoSubmission.versions),
            selectinload(VideoSubmission.reviews),
        )
        .where(*filters)
        .order_by(VideoSubmission.updated_at.desc())
    ).all()
    return [_to_response(s, title) for s, title in rows]


def get_agency_submission(
    db: Session, *, submission_id: UUID, organization_ids: tuple[UUID, ...]
) -> SubmissionResponse:
    submission, campaign = _load_submission(db, submission_id)
    if submission.organization_id not in organization_ids:
        raise AppError(
            code="forbidden",
            message="You do not have access to this submission",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return _to_response(submission, campaign.title)
