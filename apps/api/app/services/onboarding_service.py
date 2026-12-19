import re
from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.enums import AgencyMemberRole, AgencyVerificationStatus, UserRole
from app.models.identity import CreatorProfile, Organization, OrganizationMembership
from app.schemas.auth import AgencyOnboardingInput, CreatorProfileInput
from app.services.audit import enqueue_outbox_event, record_audit_log


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned[:90] or "agency"


def _unique_org_slug(db: Session, legal_name: str) -> str:
    base = _slugify(legal_name)
    slug = base
    suffix = 2
    while db.scalar(select(Organization.id).where(Organization.slug == slug)) is not None:
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


def upsert_creator_profile(
    db: Session,
    *,
    user_id: UUID,
    role: str,
    payload: CreatorProfileInput,
    ip_address: str | None = None,
) -> CreatorProfile:
    if role != UserRole.CREATOR.value:
        raise AppError(
            code="forbidden",
            message="Only creator accounts can manage a creator profile",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    profile = db.scalar(select(CreatorProfile).where(CreatorProfile.user_id == user_id))
    now = datetime.now(UTC)
    if profile is None:
        profile = CreatorProfile(
            user_id=user_id,
            display_name=payload.display_name.strip(),
            bio=payload.bio.strip() if payload.bio else None,
            country_code=payload.country_code,
            niches=payload.niches,
            onboarding_completed_at=now,
        )
        db.add(profile)
        action = "creator.onboarding_completed"
    else:
        profile.display_name = payload.display_name.strip()
        profile.bio = payload.bio.strip() if payload.bio else None
        profile.country_code = payload.country_code
        profile.niches = payload.niches
        if profile.onboarding_completed_at is None:
            profile.onboarding_completed_at = now
        action = "creator.profile_updated"

    db.flush()
    record_audit_log(
        db,
        action=action,
        resource_type="creator_profile",
        resource_id=profile.id,
        actor_user_id=user_id,
        actor_role=role,
        metadata={"country_code": profile.country_code, "niches_count": len(profile.niches)},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="creator_profile",
        aggregate_id=profile.id,
        event_type=action,
        payload={
            "creator_user_id": str(user_id),
            "country_code": profile.country_code,
            "niches": profile.niches,
        },
    )
    db.commit()
    db.refresh(profile)
    return profile


def get_creator_profile(db: Session, user_id: UUID) -> CreatorProfile:
    profile = db.scalar(select(CreatorProfile).where(CreatorProfile.user_id == user_id))
    if profile is None:
        raise AppError(
            code="profile_not_found",
            message="Creator profile not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return profile


def submit_agency_onboarding(
    db: Session,
    *,
    user_id: UUID,
    role: str,
    payload: AgencyOnboardingInput,
    ip_address: str | None = None,
) -> Organization:
    if role != UserRole.AGENCY.value:
        raise AppError(
            code="forbidden",
            message="Only agency accounts can create an organization",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    existing = db.scalar(
        select(Organization)
        .join(OrganizationMembership, OrganizationMembership.organization_id == Organization.id)
        .where(OrganizationMembership.user_id == user_id)
    )
    if existing is not None:
        existing.legal_name = payload.legal_name.strip()
        existing.website = payload.website
        existing.business_email = payload.business_email
        existing.contact_person = payload.contact_person.strip()
        existing.description = payload.description.strip() if payload.description else None
        existing.business_details = payload.business_details
        action = "organization.profile_updated"
        org = existing
    else:
        org = Organization(
            legal_name=payload.legal_name.strip(),
            slug=_unique_org_slug(db, payload.legal_name),
            website=payload.website,
            business_email=payload.business_email,
            contact_person=payload.contact_person.strip(),
            description=payload.description.strip() if payload.description else None,
            business_details=payload.business_details,
            verification_status=AgencyVerificationStatus.PENDING.value,
        )
        db.add(org)
        db.flush()
        db.add(
            OrganizationMembership(
                organization_id=org.id,
                user_id=user_id,
                member_role=AgencyMemberRole.OWNER.value,
            )
        )
        action = "organization.onboarding_submitted"

    record_audit_log(
        db,
        action=action,
        resource_type="organization",
        resource_id=org.id,
        actor_user_id=user_id,
        actor_role=role,
        organization_id=org.id,
        metadata={"verification_status": org.verification_status},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="organization",
        aggregate_id=org.id,
        event_type=action,
        payload={
            "organization_id": str(org.id),
            "verification_status": org.verification_status,
        },
    )
    db.commit()
    db.refresh(org)
    return org


def get_user_organization(db: Session, user_id: UUID) -> Organization:
    org = db.scalar(
        select(Organization)
        .join(OrganizationMembership, OrganizationMembership.organization_id == Organization.id)
        .where(OrganizationMembership.user_id == user_id)
    )
    if org is None:
        raise AppError(
            code="organization_not_found",
            message="No organization found for this account",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return org
