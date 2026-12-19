from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class ApplicationCreateRequest(BaseModel):
    message: str = Field(min_length=10, max_length=3000)


class ApplicationDecisionRequest(BaseModel):
    decision: Literal["accepted", "rejected"]
    decision_comment: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def require_comment_on_reject(self):
        if self.decision == "rejected" and not (
            self.decision_comment and self.decision_comment.strip()
        ):
            raise ValueError("A decision comment is required when rejecting an application")
        return self


class ApplicationResponse(BaseModel):
    id: UUID
    campaign_id: UUID
    campaign_title: str
    campaign_slug: str
    organization_id: UUID
    creator_user_id: UUID
    creator_display_name: str | None = None
    message: str
    status: str
    applied_at: datetime
    reviewed_at: datetime | None
    reviewed_by: UUID | None
    decision_comment: str | None


class CampaignMemberResponse(BaseModel):
    id: UUID
    campaign_id: UUID
    campaign_title: str
    campaign_slug: str
    organization_id: UUID
    organization_name: str
    creator_user_id: UUID
    creator_display_name: str | None = None
    application_id: UUID
    status: str
    joined_at: datetime
