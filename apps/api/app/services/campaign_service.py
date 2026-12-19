import re
from datetime import UTC, datetime
from math import ceil
from uuid import UUID

from fastapi import status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.campaigns import Campaign
from app.models.enums import AgencyVerificationStatus, CampaignStatus, CompensationType
from app.models.identity import Organization
from app.schemas.campaigns import (
    CampaignCreateRequest,
    CampaignDetailResponse,
    CampaignSummaryResponse,
    CampaignUpdateRequest,
)
from app.schemas.common import PaginatedResponse
from app.services.audit import enqueue_outbox_event, record_audit_log
from app.services.onboarding_service import get_user_organization

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    CampaignStatus.DRAFT.value: {CampaignStatus.PUBLISHED.value, CampaignStatus.ARCHIVED.value},
    CampaignStatus.PUBLISHED.value: {
        CampaignStatus.PAUSED.value,
        CampaignStatus.ACTIVE.value,
        CampaignStatus.COMPLETED.value,
    },
    CampaignStatus.PAUSED.value: {
        CampaignStatus.PUBLISHED.value,
        CampaignStatus.ACTIVE.value,
        CampaignStatus.COMPLETED.value,
    },
    CampaignStatus.ACTIVE.value: {CampaignStatus.PAUSED.value, CampaignStatus.COMPLETED.value},
    CampaignStatus.COMPLETED.value: {CampaignStatus.ARCHIVED.value},
    CampaignStatus.ARCHIVED.value: set(),
}

PUBLIC_LIST_STATUSES = (CampaignStatus.PUBLISHED.value, CampaignStatus.ACTIVE.value)
PUBLIC_DETAIL_STATUSES = (
    CampaignStatus.PUBLISHED.value,
    CampaignStatus.ACTIVE.value,
    CampaignStatus.COMPLETED.value,
)


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned[:120] or "campaign"


def _unique_campaign_slug(db: Session, title: str) -> str:
    base = _slugify(title)
    slug = base
    suffix = 2
    while db.scalar(select(Campaign.id).where(Campaign.slug == slug)) is not None:
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def _ensure_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _to_summary(campaign: Campaign, org_name: str) -> CampaignSummaryResponse:
    return CampaignSummaryResponse(
        id=campaign.id,
        organization_id=campaign.organization_id,
        organization_name=org_name,
        title=campaign.title,
        slug=campaign.slug,
        platform=campaign.platform,
        category=campaign.category,
        content_type=campaign.content_type,
        compensation_type=campaign.compensation_type,
        compensation_amount=campaign.compensation_amount,
        currency=campaign.currency,
        max_creator_slots=campaign.max_creator_slots,
        application_deadline=campaign.application_deadline,
        submission_deadline=campaign.submission_deadline,
        status=campaign.status,
        published_at=campaign.published_at,
    )


def _to_detail(campaign: Campaign, org_name: str) -> CampaignDetailResponse:
    return CampaignDetailResponse(
        **_to_summary(campaign, org_name).model_dump(),
        description=campaign.description,
        objective=campaign.objective,
        client_name=campaign.client_name,
        target_audience=campaign.target_audience,
        required_deliverables=campaign.required_deliverables,
        creator_eligibility=campaign.creator_eligibility,
        required_hashtags=campaign.required_hashtags,
        required_mentions=campaign.required_mentions,
        content_guidelines=campaign.content_guidelines,
        compensation_details=campaign.compensation_details,
        applications_open_at=campaign.applications_open_at,
        campaign_start_at=campaign.campaign_start_at,
        campaign_end_at=campaign.campaign_end_at,
        created_by=campaign.created_by,
        created_at=campaign.created_at,
        updated_at=campaign.updated_at,
        payments_processed_by_slash=False,
    )


def create_draft_campaign(
    db: Session,
    *,
    user_id: UUID,
    payload: CampaignCreateRequest,
    ip_address: str | None = None,
) -> CampaignDetailResponse:
    org = get_user_organization(db, user_id)

    campaign = Campaign(
        organization_id=org.id,
        title=payload.title.strip(),
        slug=_unique_campaign_slug(db, payload.title),
        description=payload.description.strip(),
        objective=payload.objective.strip(),
        client_name=payload.client_name.strip() if payload.client_name else None,
        platform=payload.platform.value,
        content_type=payload.content_type.strip(),
        target_audience=payload.target_audience.strip(),
        category=payload.category,
        required_deliverables=payload.required_deliverables.strip(),
        creator_eligibility=payload.creator_eligibility.strip(),
        required_hashtags=[h.strip() for h in payload.required_hashtags if h.strip()],
        required_mentions=[m.strip() for m in payload.required_mentions if m.strip()],
        content_guidelines=payload.content_guidelines.strip(),
        compensation_type=payload.compensation_type.value,
        compensation_amount=payload.compensation_amount,
        currency=payload.currency,
        compensation_details=payload.compensation_details.strip()
        if payload.compensation_details
        else None,
        max_creator_slots=payload.max_creator_slots,
        applications_open_at=_ensure_utc(payload.applications_open_at),
        application_deadline=_ensure_utc(payload.application_deadline),
        campaign_start_at=_ensure_utc(payload.campaign_start_at),
        campaign_end_at=_ensure_utc(payload.campaign_end_at),
        submission_deadline=_ensure_utc(payload.submission_deadline),
        status=CampaignStatus.DRAFT.value,
        created_by=user_id,
    )
    db.add(campaign)
    db.flush()

    record_audit_log(
        db,
        action="campaign.created",
        resource_type="campaign",
        resource_id=campaign.id,
        actor_user_id=user_id,
        actor_role="agency",
        organization_id=org.id,
        metadata={"status": campaign.status, "platform": campaign.platform},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="campaign",
        aggregate_id=campaign.id,
        event_type="campaign.created",
        payload={
            "campaign_id": str(campaign.id),
            "organization_id": str(org.id),
            "platform": campaign.platform,
            "category": campaign.category,
            "status": campaign.status,
        },
    )
    db.commit()
    db.refresh(campaign)
    return _to_detail(campaign, org.legal_name)


def list_agency_campaigns(
    db: Session,
    *,
    organization_ids: tuple[UUID, ...],
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[CampaignSummaryResponse]:
    if not organization_ids:
        return PaginatedResponse(items=[], total=0, page=page, page_size=page_size, total_pages=0)

    stmt = (
        select(Campaign, Organization.legal_name)
        .join(Organization, Organization.id == Campaign.organization_id)
        .where(Campaign.organization_id.in_(organization_ids))
    )
    count_stmt = (
        select(func.count())
        .select_from(Campaign)
        .where(Campaign.organization_id.in_(organization_ids))
    )
    if status_filter:
        stmt = stmt.where(Campaign.status == status_filter)
        count_stmt = count_stmt.where(Campaign.status == status_filter)

    total = db.scalar(count_stmt) or 0
    rows = db.execute(
        stmt.order_by(Campaign.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedResponse(
        items=[_to_summary(campaign, org_name) for campaign, org_name in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def get_agency_campaign(
    db: Session,
    *,
    campaign_id: UUID,
    organization_ids: tuple[UUID, ...],
    is_admin: bool = False,
) -> CampaignDetailResponse:
    row = db.execute(
        select(Campaign, Organization.legal_name)
        .join(Organization, Organization.id == Campaign.organization_id)
        .where(Campaign.id == campaign_id)
    ).first()
    if row is None:
        raise AppError(
            code="campaign_not_found",
            message="Campaign not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    campaign, org_name = row
    if not is_admin and campaign.organization_id not in organization_ids:
        raise AppError(
            code="forbidden",
            message="You do not have access to this campaign",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return _to_detail(campaign, org_name)


def update_agency_campaign(
    db: Session,
    *,
    campaign_id: UUID,
    user_id: UUID,
    organization_ids: tuple[UUID, ...],
    payload: CampaignUpdateRequest,
    ip_address: str | None = None,
) -> CampaignDetailResponse:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise AppError(
            code="campaign_not_found",
            message="Campaign not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if campaign.organization_id not in organization_ids:
        raise AppError(
            code="forbidden",
            message="You cannot modify another organization's campaign",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if campaign.status in (CampaignStatus.ARCHIVED.value, CampaignStatus.COMPLETED.value):
        raise AppError(
            code="campaign_locked",
            message="Completed or archived campaigns cannot be edited",
            status_code=status.HTTP_409_CONFLICT,
        )

    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        if field_name in ("platform", "compensation_type") and value is not None:
            setattr(campaign, field_name, value.value)
        elif field_name in (
            "applications_open_at",
            "application_deadline",
            "campaign_start_at",
            "campaign_end_at",
            "submission_deadline",
        ) and value is not None:
            setattr(campaign, field_name, _ensure_utc(value))
        else:
            setattr(campaign, field_name, value)

    if _ensure_utc(campaign.application_deadline) < _ensure_utc(campaign.applications_open_at):
        raise AppError(
            code="invalid_dates",
            message="application_deadline must be on or after applications_open_at",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if _ensure_utc(campaign.campaign_end_at) < _ensure_utc(campaign.campaign_start_at):
        raise AppError(
            code="invalid_dates",
            message="campaign_end_at must be on or after campaign_start_at",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if _ensure_utc(campaign.submission_deadline) < _ensure_utc(campaign.campaign_start_at):
        raise AppError(
            code="invalid_dates",
            message="submission_deadline must be on or after campaign_start_at",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if campaign.compensation_type == CompensationType.FIXED.value and (
        campaign.compensation_amount is None or not campaign.currency
    ):
        raise AppError(
            code="invalid_compensation",
            message="Fixed compensation requires both compensation_amount and currency",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    org = db.get(Organization, campaign.organization_id)
    assert org is not None
    record_audit_log(
        db,
        action="campaign.updated",
        resource_type="campaign",
        resource_id=campaign.id,
        actor_user_id=user_id,
        actor_role="agency",
        organization_id=org.id,
        metadata={"updated_fields": sorted(updates.keys())},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="campaign",
        aggregate_id=campaign.id,
        event_type="campaign.updated",
        payload={
            "campaign_id": str(campaign.id),
            "organization_id": str(org.id),
            "status": campaign.status,
            "platform": campaign.platform,
            "category": campaign.category,
        },
    )
    db.commit()
    db.refresh(campaign)
    return _to_detail(campaign, org.legal_name)


def transition_campaign_status(
    db: Session,
    *,
    campaign_id: UUID,
    user_id: UUID,
    organization_ids: tuple[UUID, ...],
    new_status: CampaignStatus,
    ip_address: str | None = None,
) -> CampaignDetailResponse:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise AppError(
            code="campaign_not_found",
            message="Campaign not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if campaign.organization_id not in organization_ids:
        raise AppError(
            code="forbidden",
            message="You cannot change the status of another organization's campaign",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    target = new_status.value
    allowed = ALLOWED_TRANSITIONS.get(campaign.status, set())
    if target not in allowed:
        raise AppError(
            code="invalid_status_transition",
            message=f"Cannot transition campaign from {campaign.status} to {target}",
            status_code=status.HTTP_409_CONFLICT,
        )

    org = db.get(Organization, campaign.organization_id)
    assert org is not None

    # Fixed product rule: ONLY verified agencies can publish or activate campaigns
    if target in (CampaignStatus.PUBLISHED.value, CampaignStatus.ACTIVE.value):
        if org.verification_status != AgencyVerificationStatus.VERIFIED.value:
            raise AppError(
                code="agency_not_verified",
                message="Only verified agencies can publish campaigns",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if campaign.published_at is None:
            campaign.published_at = datetime.now(UTC)

    previous_status = campaign.status
    campaign.status = target

    record_audit_log(
        db,
        action="campaign.status_changed",
        resource_type="campaign",
        resource_id=campaign.id,
        actor_user_id=user_id,
        actor_role="agency",
        organization_id=org.id,
        metadata={"previous_status": previous_status, "new_status": target},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="campaign",
        aggregate_id=campaign.id,
        event_type="campaign.published" if target == CampaignStatus.PUBLISHED.value else "campaign.status_changed",
        payload={
            "campaign_id": str(campaign.id),
            "organization_id": str(org.id),
            "previous_status": previous_status,
            "new_status": target,
            "platform": campaign.platform,
            "category": campaign.category,
        },
    )
    db.commit()
    db.refresh(campaign)
    return _to_detail(campaign, org.legal_name)


def list_public_campaigns(
    db: Session,
    *,
    q: str | None = None,
    platform: str | None = None,
    category: str | None = None,
    compensation_type: str | None = None,
    deadline_before: datetime | None = None,
    deadline_after: datetime | None = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[CampaignSummaryResponse]:
    base_filter = [
        Campaign.status.in_(PUBLIC_LIST_STATUSES),
        Organization.verification_status == AgencyVerificationStatus.VERIFIED.value,
    ]
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        base_filter.append(
            or_(
                Campaign.title.ilike(pattern),
                Campaign.description.ilike(pattern),
                Campaign.category.ilike(pattern),
            )
        )
    if platform:
        base_filter.append(Campaign.platform == platform)
    if category:
        base_filter.append(Campaign.category == category.strip().lower())
    if compensation_type:
        base_filter.append(Campaign.compensation_type == compensation_type)
    if deadline_before:
        base_filter.append(Campaign.application_deadline <= _ensure_utc(deadline_before))
    if deadline_after:
        base_filter.append(Campaign.application_deadline >= _ensure_utc(deadline_after))

    count_stmt = (
        select(func.count())
        .select_from(Campaign)
        .join(Organization, Organization.id == Campaign.organization_id)
        .where(*base_filter)
    )
    total = db.scalar(count_stmt) or 0

    order_col = {
        "newest": Campaign.published_at.desc(),
        "deadline_asc": Campaign.application_deadline.asc(),
        "deadline_desc": Campaign.application_deadline.desc(),
        "compensation_desc": Campaign.compensation_amount.desc(),
    }.get(sort, Campaign.published_at.desc())

    rows = db.execute(
        select(Campaign, Organization.legal_name)
        .join(Organization, Organization.id == Campaign.organization_id)
        .where(*base_filter)
        .order_by(order_col, Campaign.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedResponse(
        items=[_to_summary(campaign, org_name) for campaign, org_name in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size) if total > 0 else 0,
    )


def get_public_campaign_by_slug(db: Session, slug: str) -> CampaignDetailResponse:
    row = db.execute(
        select(Campaign, Organization.legal_name)
        .join(Organization, Organization.id == Campaign.organization_id)
        .where(
            Campaign.slug == slug,
            Campaign.status.in_(PUBLIC_DETAIL_STATUSES),
            Organization.verification_status == AgencyVerificationStatus.VERIFIED.value,
        )
    ).first()
    if row is None:
        raise AppError(
            code="campaign_not_found",
            message="Campaign not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    campaign, org_name = row
    return _to_detail(campaign, org_name)
