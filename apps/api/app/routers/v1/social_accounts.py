from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models.enums import SocialAuthStatus, SocialPlatform, UserRole
from app.models.identity import SocialAccount
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.services.audit import record_audit_log
from app.services.verification_service import (
    generate_bio_verification_code,
    verify_social_account_bio,
)

router = APIRouter(prefix="/creator/social-accounts", tags=["creator-social-accounts"])
admin_social_router = APIRouter(prefix="/admin/social-accounts", tags=["admin-social-accounts"])


class SocialAccountCreateRequest(BaseModel):
    platform: SocialPlatform
    platform_account_id: str = Field(min_length=2, max_length=160)
    handle: str | None = Field(default=None, max_length=160)
    channel_url: str | None = Field(default=None, max_length=500)

    @field_validator("channel_url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        trimmed = value.strip()
        if not trimmed.startswith(("https://", "http://")):
            raise ValueError("Channel URL must start with https:// or http://")
        return trimmed


def _honest_initial_status(platform: SocialPlatform) -> str:
    """Never mark an account as connected without approved OAuth credentials and token exchange."""
    settings = get_settings()
    if platform == SocialPlatform.YOUTUBE and settings.youtube_integration_enabled:
        return SocialAuthStatus.PENDING_APPROVAL.value
    if platform == SocialPlatform.TIKTOK and settings.tiktok_integration_enabled:
        return SocialAuthStatus.PENDING_APPROVAL.value
    if platform == SocialPlatform.INSTAGRAM and settings.instagram_integration_enabled:
        return SocialAuthStatus.PENDING_APPROVAL.value
    return SocialAuthStatus.UNAVAILABLE.value


def _serialize(r: SocialAccount) -> dict:
    return {
        "id": str(r.id),
        "platform": r.platform,
        "platform_account_id": r.platform_account_id,
        "handle": r.handle,
        "channel_url": r.channel_url,
        "authorization_status": r.authorization_status,
        "bio_verification_code": r.bio_verification_code,
        "bio_verification_status": r.bio_verification_status,
        "bio_verified_at": r.bio_verified_at.isoformat() if r.bio_verified_at else None,
        "bio_verified_method": r.bio_verified_method,
        "can_edit_bio_freely": r.bio_verification_status == "verified",
        "scopes": r.scopes,
        "connected_at": r.connected_at.isoformat() if r.connected_at else None,
        "created_at": r.created_at.isoformat(),
    }


@router.get("", summary="List creator's own linked social accounts")
def list_my_social_accounts(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.scalars(
        select(SocialAccount)
        .where(SocialAccount.creator_user_id == current_user.id)
        .order_by(SocialAccount.created_at.desc())
    ).all()
    return [_serialize(r) for r in rows]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Register a social channel and generate a bio verification code",
)
def add_social_account(
    payload: SocialAccountCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> dict:
    account = SocialAccount(
        creator_user_id=current_user.id,
        platform=payload.platform.value,
        platform_account_id=payload.platform_account_id.strip(),
        handle=payload.handle.strip() if payload.handle else None,
        channel_url=payload.channel_url,
        authorization_status=_honest_initial_status(payload.platform),
        bio_verification_code=generate_bio_verification_code(),
        bio_verification_status="pending_bio",
        scopes=[],
    )
    db.add(account)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This social account identifier is already registered",
        )
    record_audit_log(
        db,
        action="creator.social_account_added",
        resource_type="social_account",
        resource_id=account.id,
        actor_user_id=current_user.id,
        actor_role="creator",
        metadata={"platform": account.platform, "authorization_status": account.authorization_status},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(account)
    return _serialize(account)


class VerifyBioRequest(BaseModel):
    code: str | None = Field(default=None, max_length=64)


@router.post(
    "/{account_id}/verify-bio",
    summary="Verify bio contains generated SLASH ownership code anywhere in the bio",
)
def verify_bio(
    account_id: UUID,
    request: Request,
    payload: VerifyBioRequest | None = None,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> dict:
    account = db.get(SocialAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Social account not found")
    if account.creator_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return verify_social_account_bio(
        db,
        account=account,
        actor_user_id=current_user.id,
        submitted_code=payload.code if payload else None,
        ip_address=request.client.host if request.client else None,
    )


@router.delete("/{account_id}", summary="Remove own social channel record")
def delete_social_account(
    account_id: UUID,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> dict:
    account = db.get(SocialAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Social account not found")
    if account.creator_user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    db.delete(account)
    record_audit_log(
        db,
        action="creator.social_account_removed",
        resource_type="social_account",
        resource_id=account_id,
        actor_user_id=current_user.id,
        actor_role="creator",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {"deleted": True, "id": str(account_id)}


@admin_social_router.post(
    "/{account_id}/verify",
    summary="Manually verify creator social account bio ownership (admin only)",
)
def admin_verify_social_account(
    account_id: UUID,
    request: Request,
    admin: AuthenticatedUser = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> dict:
    account = db.get(SocialAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Social account not found")
    now = datetime.now(UTC)
    account.bio_verification_status = "verified"
    account.bio_verified_at = now
    account.bio_verified_method = "admin_verified"
    record_audit_log(
        db,
        action="admin.social_account_verified",
        resource_type="social_account",
        resource_id=account.id,
        actor_user_id=admin.id,
        actor_role="admin",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(account)
    return _serialize(account)
