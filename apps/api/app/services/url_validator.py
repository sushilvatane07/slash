import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

from fastapi import status

from app.core.errors import AppError
from app.models.enums import SocialPlatform

_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_INSTAGRAM_SHORTCODE_RE = re.compile(r"^[A-Za-z0-9_-]{5,40}$")
_TIKTOK_HANDLE_RE = re.compile(r"^@[A-Za-z0-9._]{2,40}$")
_TIKTOK_VIDEO_ID_RE = re.compile(r"^\d{10,25}$")

_YOUTUBE_HOSTS = frozenset({"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"})
_INSTAGRAM_HOSTS = frozenset({"instagram.com", "www.instagram.com"})
_TIKTOK_HOSTS = frozenset({"tiktok.com", "www.tiktok.com", "m.tiktok.com"})


@dataclass(frozen=True)
class NormalizedVideoUrl:
    platform: SocialPlatform
    original_url: str
    normalized_url: str
    platform_video_id: str | None


def validate_and_normalize_video_url(raw_url: str) -> NormalizedVideoUrl:
    """Strictly parse and normalize a published video URL without network requests.

    Prevents SSRF and spoofing by enforcing an exact host allowlist and pure
    string-level path extraction.
    """
    original = raw_url.strip()
    if not original or len(original) > 1000:
        raise AppError(
            code="invalid_video_url",
            message="Video URL is empty or exceeds maximum length",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    parsed = urlsplit(original)
    scheme = parsed.scheme.lower()
    if scheme not in ("https", "http"):
        raise AppError(
            code="invalid_video_url",
            message="Video URL must use https:// or http://",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if parsed.username or parsed.password:
        raise AppError(
            code="invalid_video_url",
            message="Video URL must not contain embedded credentials",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if parsed.port is not None and parsed.port not in (80, 443):
        raise AppError(
            code="invalid_video_url",
            message="Video URL must not specify a custom port",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    host = (parsed.hostname or "").lower()
    path = parsed.path or ""

    if host in _YOUTUBE_HOSTS:
        video_id: str | None = None
        if host == "youtu.be":
            candidate = path.strip("/").split("/")[0]
            if _YOUTUBE_ID_RE.match(candidate):
                video_id = candidate
                normalized = f"https://www.youtube.com/watch?v={video_id}"
            else:
                raise _bad_url("Invalid YouTube short URL format")
        elif path == "/watch":
            v_values = parse_qs(parsed.query).get("v", [])
            candidate = v_values[0] if v_values else ""
            if _YOUTUBE_ID_RE.match(candidate):
                video_id = candidate
                normalized = f"https://www.youtube.com/watch?v={video_id}"
            else:
                raise _bad_url("Invalid YouTube watch URL video ID")
        elif path.startswith("/shorts/"):
            candidate = path.removeprefix("/shorts/").strip("/").split("/")[0]
            if _YOUTUBE_ID_RE.match(candidate):
                video_id = candidate
                normalized = f"https://www.youtube.com/shorts/{video_id}"
            else:
                raise _bad_url("Invalid YouTube Shorts URL format")
        else:
            raise _bad_url("Unsupported YouTube URL path; provide a watch or Shorts video link")

        return NormalizedVideoUrl(
            platform=SocialPlatform.YOUTUBE,
            original_url=original,
            normalized_url=normalized,
            platform_video_id=video_id,
        )

    if host in _INSTAGRAM_HOSTS:
        match = re.match(r"^/(?:reel|reels)/([A-Za-z0-9_-]+)/?$", path)
        if not match or not _INSTAGRAM_SHORTCODE_RE.match(match.group(1)):
            raise _bad_url("Unsupported Instagram URL; provide an Instagram Reel link (/reel/...)")
        shortcode = match.group(1)
        return NormalizedVideoUrl(
            platform=SocialPlatform.INSTAGRAM,
            original_url=original,
            normalized_url=f"https://www.instagram.com/reel/{shortcode}/",
            platform_video_id=shortcode,
        )

    if host in _TIKTOK_HOSTS:
        parts = [p for p in path.split("/") if p]
        if (
            len(parts) == 3
            and parts[1] == "video"
            and _TIKTOK_HANDLE_RE.match(parts[0])
            and _TIKTOK_VIDEO_ID_RE.match(parts[2])
        ):
            handle, video_id = parts[0], parts[2]
            return NormalizedVideoUrl(
                platform=SocialPlatform.TIKTOK,
                original_url=original,
                normalized_url=f"https://www.tiktok.com/{handle}/video/{video_id}",
                platform_video_id=video_id,
            )
        raise _bad_url("Unsupported TikTok URL; provide a canonical /@handle/video/<id> link")

    raise AppError(
        code="unsupported_platform",
        message="Unsupported video URL domain. Only YouTube, Instagram Reels, and TikTok links are accepted.",
        status_code=status.HTTP_400_BAD_REQUEST,
    )


def _bad_url(message: str) -> AppError:
    return AppError(
        code="invalid_video_url",
        message=message,
        status_code=status.HTTP_400_BAD_REQUEST,
    )
