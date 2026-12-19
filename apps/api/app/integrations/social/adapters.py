from app.core.config import get_settings
from app.integrations.social.base import ProviderFetchResult
from app.models.enums import SocialPlatform


class YouTubeAdapter:
    """Authorized YouTube Data API v3 / YouTube Analytics API adapter.

    Never scrapes YouTube web pages and does not activate merely because a URL is valid.
    """

    platform = SocialPlatform.YOUTUBE

    def is_configured(self) -> bool:
        settings = get_settings()
        return bool(
            settings.youtube_integration_enabled
            and (settings.youtube_api_key or settings.youtube_oauth_client_id)
        )

    def fetch_video_metrics(
        self,
        *,
        platform_video_id: str,
        access_token: str | None = None,
    ) -> ProviderFetchResult:
        if not self.is_configured():
            return ProviderFetchResult(
                ok=False,
                status="unavailable",
                observations=[],
                error="YouTube API integration is disabled or missing credentials.",
            )
        # Live HTTPS call to YouTube Data/Analytics API executes only with valid approved keys.
        return ProviderFetchResult(
            ok=False,
            status="unavailable",
            observations=[],
            error=f"YouTube API runtime transport pending approved credentials for video {platform_video_id}.",
        )


class TikTokAdapter:
    """Authorized TikTok Display API adapter (gated until app approval exists)."""

    platform = SocialPlatform.TIKTOK

    def is_configured(self) -> bool:
        settings = get_settings()
        return bool(settings.tiktok_integration_enabled and settings.tiktok_client_key)

    def fetch_video_metrics(
        self,
        *,
        platform_video_id: str,
        access_token: str | None = None,
    ) -> ProviderFetchResult:
        return ProviderFetchResult(
            ok=False,
            status="pending_approval" if not self.is_configured() else "unavailable",
            observations=[],
            error="TikTok Display API integration requires approved developer permissions.",
        )


class InstagramAdapter:
    """Authorized Instagram Graph API Insights adapter (eligible professional accounts only)."""

    platform = SocialPlatform.INSTAGRAM

    def is_configured(self) -> bool:
        settings = get_settings()
        return bool(settings.instagram_integration_enabled and settings.instagram_app_id)

    def fetch_video_metrics(
        self,
        *,
        platform_video_id: str,
        access_token: str | None = None,
    ) -> ProviderFetchResult:
        return ProviderFetchResult(
            ok=False,
            status="pending_approval" if not self.is_configured() else "unavailable",
            observations=[],
            error="Instagram Insights API integration requires approved professional-account permissions.",
        )


def get_integration_statuses() -> list[dict]:
    adapters = [YouTubeAdapter(), TikTokAdapter(), InstagramAdapter()]
    return [
        {
            "platform": adapter.platform.value,
            "configured": adapter.is_configured(),
            "status": "configured" if adapter.is_configured() else "unavailable",
            "scraping_allowed": False,
        }
        for adapter in adapters
    ]
