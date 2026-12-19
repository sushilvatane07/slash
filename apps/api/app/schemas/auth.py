from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


def _normalize_email(value: str) -> str:
    return value.strip().lower()


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    # Only creator or agency allowed through public registration.
    role: Literal["creator", "agency"]
    confirmed_adult_18_plus: bool
    policy_acknowledged: bool
    policy_version: str = Field(default="draft-v1", min_length=1, max_length=64)

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return _normalize_email(value) if isinstance(value, str) else value

    @field_validator("confirmed_adult_18_plus")
    @classmethod
    def must_be_adult(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("Registration is restricted to adults aged 18 or above")
        return value

    @field_validator("policy_acknowledged")
    @classmethod
    def must_acknowledge_policies(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("Policy acknowledgement is required to register")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return _normalize_email(value) if isinstance(value, str) else value


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return _normalize_email(value) if isinstance(value, str) else value


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=10, max_length=128)


class AdminBootstrapRequest(BaseModel):
    bootstrap_secret: str = Field(min_length=1, max_length=256)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return _normalize_email(value) if isinstance(value, str) else value


class CreatorProfileInput(BaseModel):
    display_name: str = Field(min_length=2, max_length=120)
    bio: str | None = Field(default=None, max_length=1500)
    country_code: str | None = Field(default=None, min_length=2, max_length=2)
    niches: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("country_code")
    @classmethod
    def upper_country(cls, value: str | None) -> str | None:
        return value.upper() if value else None

    @field_validator("niches")
    @classmethod
    def clean_niches(cls, values: list[str]) -> list[str]:
        cleaned = []
        seen: set[str] = set()
        for item in values:
            tag = item.strip().lower()
            if tag and tag not in seen:
                seen.add(tag)
                cleaned.append(tag[:60])
        return cleaned


class CreatorProfileResponse(BaseModel):
    id: UUID
    user_id: UUID
    display_name: str
    bio: str | None
    country_code: str | None
    niches: list[str]
    onboarding_completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AgencyOnboardingInput(BaseModel):
    legal_name: str = Field(min_length=2, max_length=200)
    website: str | None = Field(default=None, max_length=500)
    business_email: EmailStr
    contact_person: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    business_details: dict = Field(default_factory=dict)

    @field_validator("business_email", mode="before")
    @classmethod
    def clean_email(cls, value: str) -> str:
        return _normalize_email(value) if isinstance(value, str) else value

    @field_validator("website")
    @classmethod
    def validate_website_scheme(cls, value: str | None) -> str | None:
        if not value:
            return None
        trimmed = value.strip()
        if not trimmed.startswith(("https://", "http://")):
            raise ValueError("Website URL must start with https:// or http://")
        return trimmed


class OrganizationSummaryResponse(BaseModel):
    id: UUID
    legal_name: str
    slug: str
    website: str | None
    business_email: str
    contact_person: str
    description: str | None
    verification_status: str
    verification_comment: str | None
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class UserSummaryResponse(BaseModel):
    id: UUID
    email: str
    role: str
    status: str
    email_verified: bool
    email_verified_at: datetime | None
    onboarding_completed: bool
    creator_profile: CreatorProfileResponse | None = None
    organization: OrganizationSummaryResponse | None = None


class AuthSessionResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in_minutes: int
    user: UserSummaryResponse
    verification_email_status: Literal["sent", "unconfigured", "not_applicable"] = "not_applicable"


class MessageResponse(BaseModel):
    message: str
    email_delivery_status: Literal["sent", "unconfigured", "not_applicable"] = "not_applicable"
