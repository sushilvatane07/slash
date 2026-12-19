from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now
from app.db.types import JSONPayload, StringList
from app.models.enums import (
    AgencyMemberRole,
    AgencyVerificationStatus,
    SocialAuthStatus,
    SocialPlatform,
    UserRole,
    UserStatus,
)


def _in_clause(values: list[str]) -> str:
    return ", ".join(f"'{v}'" for v in values)


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(f"role IN ({_in_clause([e.value for e in UserRole])})", name="role_valid"),
        CheckConstraint(
            f"status IN ({_in_clause([e.value for e in UserStatus])})", name="status_valid"
        ),
    )

    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    # Null when authentication is delegated exclusively to Supabase Auth
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=UserStatus.ACTIVE.value, index=True
    )
    email_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    confirmed_adult_18_plus: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confirmed_adult_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    policy_acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    policy_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    creator_profile: Mapped["CreatorProfile | None"] = relationship(
        back_populates="user", uselist=False
    )
    memberships: Mapped[list["OrganizationMembership"]] = relationship(back_populates="user")


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint(
            f"verification_status IN ({_in_clause([e.value for e in AgencyVerificationStatus])})",
            name="verification_status_valid",
        ),
    )

    legal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    business_email: Mapped[str] = mapped_column(String(320), nullable=False)
    contact_person: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    business_details: Mapped[dict] = mapped_column(JSONPayload(), nullable=False, default=dict)
    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=AgencyVerificationStatus.PENDING.value,
        index=True,
    )
    verified_by: Mapped[UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_comment: Mapped[str | None] = mapped_column(Text, nullable=True)

    memberships: Mapped[list["OrganizationMembership"]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )


class OrganizationMembership(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "organization_memberships"
    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", name="org_user"),
        CheckConstraint(
            f"member_role IN ({_in_clause([e.value for e in AgencyMemberRole])})",
            name="member_role_valid",
        ),
        Index("ix_org_memberships_user_org", "user_id", "organization_id"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    member_role: Mapped[str] = mapped_column(
        String(24), nullable=False, default=AgencyMemberRole.MEMBER.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    organization: Mapped[Organization] = relationship(back_populates="memberships")
    user: Mapped[User] = relationship(back_populates="memberships")


class CreatorProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "creator_profiles"

    user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    country_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    niches: Mapped[list[str]] = mapped_column(StringList(), nullable=False, default=list)
    onboarding_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped[User] = relationship(back_populates="creator_profile")


class SocialAccount(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "social_accounts"
    __table_args__ = (
        UniqueConstraint("platform", "platform_account_id", name="platform_account"),
        CheckConstraint(
            f"platform IN ({_in_clause([e.value for e in SocialPlatform])})",
            name="platform_valid",
        ),
        CheckConstraint(
            f"authorization_status IN ({_in_clause([e.value for e in SocialAuthStatus])})",
            name="auth_status_valid",
        ),
    )

    creator_user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    platform_account_id: Mapped[str] = mapped_column(String(160), nullable=False)
    handle: Mapped[str | None] = mapped_column(String(160), nullable=True)
    channel_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    authorization_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SocialAuthStatus.PENDING_APPROVAL.value
    )
    scopes: Mapped[list[str]] = mapped_column(StringList(), nullable=False, default=list)
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_refreshed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    bio_verification_code: Mapped[str | None] = mapped_column(
        String(64), unique=True, nullable=True
    )
    bio_verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_bio"
    )
    bio_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    bio_verified_method: Mapped[str | None] = mapped_column(String(32), nullable=True)


class ApiConnection(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Server-only encrypted OAuth tokens and provider sync status."""

    __tablename__ = "api_connections"
    __table_args__ = (
        CheckConstraint(
            f"provider IN ({_in_clause([e.value for e in SocialPlatform])})",
            name="provider_valid",
        ),
    )

    social_account_id: Mapped[UUID | None] = mapped_column(
        GUID(), ForeignKey("social_accounts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    provider: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    encrypted_access_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_version: Mapped[str] = mapped_column(String(16), nullable=False, default="v1")
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SocialAuthStatus.UNAVAILABLE.value
    )
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuthToken(UUIDPrimaryKeyMixin, Base):
    """Single-use expiring token (stored strictly as SHA-256 hash)."""

    __tablename__ = "auth_tokens"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('email_verification', 'password_reset')",
            name="purpose_valid",
        ),
        Index("ix_auth_tokens_user_purpose", "user_id", "purpose"),
    )

    user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class OrganizationCreatorBan(UUIDPrimaryKeyMixin, Base):
    """Tenant-scoped creator ban enforced strictly inside one agency organization.

    Does NOT ban the creator globally or affect their access to other agencies.
    """

    __tablename__ = "organization_creator_bans"
    __table_args__ = (
        UniqueConstraint("organization_id", "creator_user_id", name="org_creator_ban"),
    )

    organization_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    creator_user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    banned_by: Mapped[UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
