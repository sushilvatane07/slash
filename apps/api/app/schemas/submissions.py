from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class SubmissionCreateRequest(BaseModel):
    campaign_member_id: UUID
    video_url: str = Field(min_length=10, max_length=1000)
    notes: str | None = Field(default=None, max_length=2000)


class SubmissionResubmitRequest(BaseModel):
    video_url: str = Field(min_length=10, max_length=1000)
    notes: str | None = Field(default=None, max_length=2000)


class SubmissionReviewRequest(BaseModel):
    decision: Literal["under_review", "changes_requested", "approved", "rejected"]
    comment: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def require_comment_for_changes_or_reject(self):
        if self.decision in ("changes_requested", "rejected") and not (
            self.comment and self.comment.strip()
        ):
            raise ValueError("A review comment is required when requesting changes or rejecting")
        return self


class SubmissionVersionResponse(BaseModel):
    id: UUID
    version_number: int
    original_url: str
    normalized_url: str
    platform_video_id: str | None
    notes: str | None
    created_by: UUID
    created_at: datetime


class SubmissionReviewResponse(BaseModel):
    id: UUID
    submission_version_id: UUID
    reviewer_user_id: UUID
    previous_status: str
    new_status: str
    comment: str | None
    reviewed_at: datetime


class SubmissionResponse(BaseModel):
    id: UUID
    campaign_member_id: UUID
    campaign_id: UUID
    campaign_title: str
    organization_id: UUID
    creator_user_id: UUID
    platform: str
    current_version_number: int
    status: str
    submitted_at: datetime
    updated_at: datetime
    owner_channel_id: str | None = None
    ownership_status: str = "unchecked"
    last_stats_sync_at: datetime | None = None
    last_stats_sync_status: str | None = None
    versions: list[SubmissionVersionResponse] = Field(default_factory=list)
    reviews: list[SubmissionReviewResponse] = Field(default_factory=list)
