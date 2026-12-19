from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol

from app.models.enums import MetricVerificationStatus, SocialPlatform


@dataclass(frozen=True)
class MetricObservationInput:
    platform: SocialPlatform
    platform_video_id: str | None
    metric_name: str
    metric_value: Decimal | None  # Missing values MUST remain None, never 0.
    captured_at: datetime
    provider: str
    verification_status: MetricVerificationStatus
    authorization_source: str
    metric_definition_version: str = "v1"


@dataclass(frozen=True)
class ProviderFetchResult:
    ok: bool
    status: str  # "ok" | "unavailable" | "pending_approval" | "error"
    observations: list[MetricObservationInput]
    error: str | None = None


class SocialProviderAdapter(Protocol):
    platform: SocialPlatform

    def is_configured(self) -> bool: ...

    def fetch_video_metrics(
        self,
        *,
        platform_video_id: str,
        access_token: str | None = None,
    ) -> ProviderFetchResult: ...
