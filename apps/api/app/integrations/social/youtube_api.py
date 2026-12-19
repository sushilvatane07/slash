"""Official YouTube Data API v3 helper for bio verification and video statistics.

Security guarantees:
- Calls ONLY fixed official Google API host (`www.googleapis.com/youtube/v3`).
- Never scrapes web pages and never fetches user-provided URLs.
- Missing statistic counts remain `None` (never converted to 0).
- Returns honest `unconfigured` status when `YOUTUBE_API_KEY` is missing.
"""

from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import urlsplit

import httpx

from app.core.config import get_settings

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"


@dataclass(frozen=True)
class YouTubeChannelInfo:
    ok: bool
    status: str  # "ok" | "unconfigured" | "not_found" | "error"
    channel_id: str | None = None
    description: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class YouTubeVideoStats:
    ok: bool
    status: str  # "ok" | "unconfigured" | "not_found" | "error"
    channel_id: str | None = None
    views: Decimal | None = None
    likes: Decimal | None = None
    comments: Decimal | None = None
    error: str | None = None


def _parse_decimal_opt(raw: str | int | None) -> Decimal | None:
    if raw is None or raw == "":
        return None
    try:
        return Decimal(str(raw))
    except ArithmeticError:
        return None


def extract_youtube_channel_ref(raw_ref: str) -> str:
    """Extract a UC... channel ID or @handle from raw input or a YouTube URL."""
    cleaned = raw_ref.strip()
    if cleaned.startswith(("http://", "https://")):
        parsed = urlsplit(cleaned)
        parts = [p for p in (parsed.path or "").split("/") if p]
        if len(parts) >= 2 and parts[0] == "channel" and parts[1].startswith("UC"):
            return parts[1]
        if parts and parts[0].startswith("@"):
            return parts[0]
    return cleaned


def fetch_youtube_channel_bio(account_ref: str) -> YouTubeChannelInfo:
    settings = get_settings()
    if not settings.youtube_api_key:
        return YouTubeChannelInfo(
            ok=False,
            status="unconfigured",
            error="YOUTUBE_API_KEY is not configured.",
        )

    params: dict[str, str] = {
        "part": "snippet",
        "key": settings.youtube_api_key,
    }
    cleaned = extract_youtube_channel_ref(account_ref)
    if cleaned.startswith("UC"):
        params["id"] = cleaned
    else:
        params["forHandle"] = cleaned.lstrip("@")

    try:
        with httpx.Client(timeout=10.0) as http:
            res = http.get(f"{YOUTUBE_API_BASE}/channels", params=params)
            res.raise_for_status()
            items = res.json().get("items") or []
    except httpx.HTTPError as exc:
        return YouTubeChannelInfo(ok=False, status="error", error=type(exc).__name__)

    if not items:
        return YouTubeChannelInfo(
            ok=False, status="not_found", error="YouTube channel not found via API."
        )

    item = items[0]
    snippet = item.get("snippet") or {}
    return YouTubeChannelInfo(
        ok=True,
        status="ok",
        channel_id=item.get("id"),
        description=snippet.get("description") or "",
    )


def fetch_youtube_video_details_and_stats(video_id: str) -> YouTubeVideoStats:
    settings = get_settings()
    if not settings.youtube_api_key:
        return YouTubeVideoStats(
            ok=False,
            status="unconfigured",
            error="YOUTUBE_API_KEY is not configured.",
        )

    try:
        with httpx.Client(timeout=10.0) as http:
            res = http.get(
                f"{YOUTUBE_API_BASE}/videos",
                params={
                    "part": "snippet,statistics",
                    "id": video_id.strip(),
                    "key": settings.youtube_api_key,
                },
            )
            res.raise_for_status()
            items = res.json().get("items") or []
    except httpx.HTTPError as exc:
        return YouTubeVideoStats(ok=False, status="error", error=type(exc).__name__)

    if not items:
        return YouTubeVideoStats(
            ok=False, status="not_found", error="YouTube video not found or private."
        )

    item = items[0]
    snippet = item.get("snippet") or {}
    stats = item.get("statistics") or {}
    return YouTubeVideoStats(
        ok=True,
        status="ok",
        channel_id=snippet.get("channelId"),
        views=_parse_decimal_opt(stats.get("viewCount")),
        likes=_parse_decimal_opt(stats.get("likeCount")),
        comments=_parse_decimal_opt(stats.get("commentCount")),
    )
