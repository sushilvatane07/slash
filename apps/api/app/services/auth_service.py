from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    constant_time_equals,
    create_access_token,
    generate_one_time_token,
    hash_one_time_token,
    hash_password,
    verify_password,
)
from app.models.enums import UserRole, UserStatus
from app.models.identity import (
    AuthToken,
    CreatorProfile,
    Organization,
    OrganizationMembership,
    User,
)
from app.schemas.auth import (
    AdminBootstrapRequest,
    CreatorProfileResponse,
    LoginRequest,
    OrganizationSummaryResponse,
    RegisterRequest,
    UserSummaryResponse,
)
from app.services.audit import enqueue_outbox_event, record_audit_log

EMAIL_VERIFICATION_TTL_HOURS = 24
PASSWORD_RESET_TTL_HOURS = 1


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _email_delivery_status() -> Literal["sent", "unconfigured"]:
    """Report honest delivery state when no email provider is configured."""
    settings = get_settings()
    return "sent" if settings.email_provider != "unconfigured" else "unconfigured"


def build_user_summary(db: Session, user: User) -> UserSummaryResponse:
    creator_profile = db.scalar(select(CreatorProfile).where(CreatorProfile.user_id == user.id))
    org = db.scalar(
        select(Organization)
        .join(OrganizationMembership, OrganizationMembership.organization_id == Organization.id)
        .where(OrganizationMembership.user_id == user.id)
    )
    onboarding_completed = (
        creator_profile is not None and creator_profile.onboarding_completed_at is not None
        if user.role == UserRole.CREATOR.value
        else org is not None
        if user.role == UserRole.AGENCY.value
        else True
    )
    return UserSummaryResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        status=user.status,
        email_verified=user.email_verified_at is not None,
        email_verified_at=user.email_verified_at,
        onboarding_completed=onboarding_completed,
        creator_profile=CreatorProfileResponse.model_validate(
            creator_profile, from_attributes=True
        )
        if creator_profile
        else None,
        organization=OrganizationSummaryResponse.model_validate(org, from_attributes=True)
        if org
        else None,
    )


def _issue_auth_token(db: Session, user_id: UUID, purpose: str, ttl_hours: int) -> str:
    raw, digest = generate_one_time_token()
    token = AuthToken(
        user_id=user_id,
        purpose=purpose,
        token_hash=digest,
        expires_at=_utc_now() + timedelta(hours=ttl_hours),
    )
    db.add(token)
    return raw


def register_user(
    db: Session,
    payload: RegisterRequest,
    *,
    ip_address: str | None = None,
) -> tuple[User, str, str, Literal["sent", "unconfigured"]]:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise AppError(
            code="email_already_registered",
            message="An account with this email address already exists",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = _utc_now()
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        status=UserStatus.ACTIVE.value,
        confirmed_adult_18_plus=True,
        confirmed_adult_at=now,
        policy_acknowledged_at=now,
        policy_version=payload.policy_version,
    )
    db.add(user)
    db.flush()

    _issue_auth_token(
        db,
        user.id,
        purpose="email_verification",
        ttl_hours=EMAIL_VERIFICATION_TTL_HOURS,
    )

    record_audit_log(
        db,
        action="auth.register",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role,
        metadata={"role": user.role, "policy_version": payload.policy_version},
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="user",
        aggregate_id=user.id,
        event_type="user.registered",
        payload={"user_id": str(user.id), "role": user.role, "registered_at": now.isoformat()},
    )
    db.commit()
    db.refresh(user)

    access_token = create_access_token(user.id, role=user.role)
    return user, access_token, user.role, _email_delivery_status()


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    *,
    ip_address: str | None = None,
) -> tuple[User, str]:
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not user.password_hash:
        raise AppError(
            code="invalid_credentials",
            message="Invalid email or password",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if not verify_password(payload.password, user.password_hash):
        raise AppError(
            code="invalid_credentials",
            message="Invalid email or password",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if user.status != UserStatus.ACTIVE.value:
        raise AppError(
            code="account_disabled",
            message="This account is disabled or pending deletion",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    user.last_login_at = _utc_now()
    record_audit_log(
        db,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)

    return user, create_access_token(user.id, role=user.role)


def verify_email_token(
    db: Session,
    raw_token: str,
    *,
    ip_address: str | None = None,
) -> User:
    digest = hash_one_time_token(raw_token)
    record = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == digest,
            AuthToken.purpose == "email_verification",
        )
    )
    now = _utc_now()
    if record is None or record.consumed_at is not None or _ensure_utc(record.expires_at) < now:
        raise AppError(
            code="invalid_verification_token",
            message="Verification token is invalid or has expired",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = db.get(User, record.user_id)
    if user is None:
        raise AppError(
            code="invalid_verification_token",
            message="Verification token is invalid or has expired",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    record.consumed_at = now
    user.email_verified_at = now
    record_audit_log(
        db,
        action="auth.email_verified",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user


def request_password_reset(
    db: Session,
    email: str,
    *,
    ip_address: str | None = None,
) -> Literal["sent", "unconfigured", "not_applicable"]:
    user = db.scalar(select(User).where(User.email == email))
    if user is None or user.status != UserStatus.ACTIVE.value:
        # Non-enumerating response
        return "not_applicable"

    _issue_auth_token(
        db,
        user.id,
        purpose="password_reset",
        ttl_hours=PASSWORD_RESET_TTL_HOURS,
    )
    record_audit_log(
        db,
        action="auth.password_reset_requested",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role,
        ip_address=ip_address,
    )
    db.commit()
    return _email_delivery_status()


def reset_password_with_token(
    db: Session,
    raw_token: str,
    new_password: str,
    *,
    ip_address: str | None = None,
) -> None:
    digest = hash_one_time_token(raw_token)
    record = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == digest,
            AuthToken.purpose == "password_reset",
        )
    )
    now = _utc_now()
    if record is None or record.consumed_at is not None or _ensure_utc(record.expires_at) < now:
        raise AppError(
            code="invalid_reset_token",
            message="Password reset token is invalid or has expired",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = db.get(User, record.user_id)
    if user is None or user.status != UserStatus.ACTIVE.value:
        raise AppError(
            code="invalid_reset_token",
            message="Password reset token is invalid or has expired",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    record.consumed_at = now
    user.password_hash = hash_password(new_password)
    record_audit_log(
        db,
        action="auth.password_reset_completed",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role,
        ip_address=ip_address,
    )
    db.commit()


def bootstrap_admin(
    db: Session,
    payload: AdminBootstrapRequest,
    *,
    ip_address: str | None = None,
) -> tuple[User, str]:
    settings = get_settings()
    if not settings.admin_invite_bootstrap_secret:
        raise AppError(
            code="not_found",
            message="Admin bootstrap is disabled",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if not constant_time_equals(payload.bootstrap_secret, settings.admin_invite_bootstrap_secret):
        raise AppError(
            code="forbidden",
            message="Invalid bootstrap secret",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise AppError(
            code="email_already_registered",
            message="An account with this email already exists",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = _utc_now()
    admin = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=UserRole.ADMIN.value,
        status=UserStatus.ACTIVE.value,
        email_verified_at=now,
        confirmed_adult_18_plus=True,
        confirmed_adult_at=now,
        policy_acknowledged_at=now,
        policy_version="admin-invite",
    )
    db.add(admin)
    db.flush()

    record_audit_log(
        db,
        action="auth.admin_bootstrapped",
        resource_type="user",
        resource_id=admin.id,
        actor_user_id=admin.id,
        actor_role=admin.role,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(admin)

    return admin, create_access_token(admin.id, role=admin.role)
