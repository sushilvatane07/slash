from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.enums import CampaignPlatform, CampaignStatus, CompensationType


class AgencyVerificationDecisionRequest(BaseModel):
    status: Literal["verified", "rejected", "suspended"]
    comment: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def require_comment_for_negative_decision(self):
        if self.status in ("rejected", "suspended") and not (self.comment and self.comment.strip()):
            raise ValueError("A comment is required when rejecting or suspending an agency")
        return self


class CampaignCreateRequest(BaseModel):
    title: str = Field(min_length=4, max_length=200)
    description: str = Field(min_length=20, max_length=10000)
    objective: str = Field(min_length=4, max_length=300)
    client_name: str | None = Field(default=None, max_length=200)
    platform: CampaignPlatform
    content_type: str = Field(min_length=2, max_length=100)
    target_audience: str = Field(min_length=3, max_length=2000)
    category: str = Field(min_length=2, max_length=100)
    required_deliverables: str = Field(min_length=5, max_length=3000)
    creator_eligibility: str = Field(min_length=3, max_length=2000)
    required_hashtags: list[str] = Field(default_factory=list, max_length=30)
    required_mentions: list[str] = Field(default_factory=list, max_length=30)
    content_guidelines: str = Field(min_length=10, max_length=5000)
    compensation_type: CompensationType
    compensation_amount: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    compensation_details: str | None = Field(default=None, max_length=2000)
    max_creator_slots: int = Field(gt=0, le=10000)
    applications_open_at: datetime
    application_deadline: datetime
    campaign_start_at: datetime
    campaign_end_at: datetime
    submission_deadline: datetime

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        return value.upper() if value else None

    @model_validator(mode="after")
    def validate_dates_and_compensation(self):
        if self.application_deadline < self.applications_open_at:
            raise ValueError("application_deadline must be on or after applications_open_at")
        if self.campaign_end_at < self.campaign_start_at:
            raise ValueError("campaign_end_at must be on or after campaign_start_at")
        if self.submission_deadline < self.campaign_start_at:
            raise ValueError("submission_deadline must be on or after campaign_start_at")
        if self.compensation_type == CompensationType.FIXED and (
            self.compensation_amount is None or not self.currency
        ):
            raise ValueError("Fixed compensation requires both compensation_amount and currency")
        return self


class CampaignUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=4, max_length=200)
    description: str | None = Field(default=None, min_length=20, max_length=10000)
    objective: str | None = Field(default=None, min_length=4, max_length=300)
    client_name: str | None = Field(default=None, max_length=200)
    platform: CampaignPlatform | None = None
    content_type: str | None = Field(default=None, min_length=2, max_length=100)
    target_audience: str | None = Field(default=None, min_length=3, max_length=2000)
    category: str | None = Field(default=None, min_length=2, max_length=100)
    required_deliverables: str | None = Field(default=None, min_length=5, max_length=3000)
    creator_eligibility: str | None = Field(default=None, min_length=3, max_length=2000)
    required_hashtags: list[str] | None = Field(default=None, max_length=30)
    required_mentions: list[str] | None = Field(default=None, max_length=30)
    content_guidelines: str | None = Field(default=None, min_length=10, max_length=5000)
    compensation_type: CompensationType | None = None
    compensation_amount: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    compensation_details: str | None = Field(default=None, max_length=2000)
    max_creator_slots: int | None = Field(default=None, gt=0, le=10000)
    applications_open_at: datetime | None = None
    application_deadline: datetime | None = None
    campaign_start_at: datetime | None = None
    campaign_end_at: datetime | None = None
    submission_deadline: datetime | None = None


class CampaignStatusTransitionRequest(BaseModel):
    status: CampaignStatus


class CampaignSummaryResponse(BaseModel):
    id: UUID
    organization_id: UUID
    organization_name: str
    title: str
    slug: str
    platform: str
    category: str
    content_type: str
    compensation_type: str
    compensation_amount: Decimal | None
    currency: str | None
    max_creator_slots: int
    application_deadline: datetime
    submission_deadline: datetime
    status: str
    published_at: datetime | None


class CampaignDetailResponse(CampaignSummaryResponse):
    description: str
    objective: str
    client_name: str | None
    target_audience: str
    required_deliverables: str
    creator_eligibility: str
    required_hashtags: list[str]
    required_mentions: list[str]
    content_guidelines: str
    compensation_details: str | None
    applications_open_at: datetime
    campaign_start_at: datetime
    campaign_end_at: datetime
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    payments_processed_by_slash: bool = False
