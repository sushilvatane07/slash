"""Bio code ownership verification and video link statistics synchronization."""

import re
import secrets
import string
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.social.base import MetricObservationInput
from app.integrations.social.youtube_api import (
    fetch_youtube_channel_bio,
    fetch_youtube_video_details_and_stats,
)
from app.models.enums import MetricVerificationStatus, SocialPlatform
from app.models.identity import SocialAccount
from app.models.submissions import VideoSubmission
from app.services.audit import enqueue_outbox_event, record_audit_log
from app.services.growth_engine import ingest_metric_snapshot

_CODE_ALPHABET = string.ascii_uppercase + string.digits


def generate_bio_verification_code() -> str:
    """Generate a unique human-pasteable ownership verification code."""
    suffix = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(10))
    return f"SLASH-VERIFY-{suffix}"


_INVISIBLE_CHARS_RE = re.compile(r"[\u200b\u200c\u200d\ufeff\s]+")


def normalize_verification_token(text: str) -> str:
    """Remove whitespace and zero-width characters and uppercase for reliable bio matching."""
    return _INVISIBLE_CHARS_RE.sub("", text).upper()


def bio_contains_verification_code(bio_text: str, expected_code: str) -> bool:
    """Return True if expected_code appears anywhere in bio_text (case/whitespace tolerant)."""
    if not bio_text or not expected_code:
        return False
    return normalize_verification_token(expected_code) in normalize_verification_token(bio_text)


def verify_social_account_bio(
    db: Session,
    *,
    account: SocialAccount,
    actor_user_id: UUID,
    submitted_code: str | None = None,
    ip_address: str | None = None,
) -> dict:
    """Verify creator bio contains their generated SLASH code via approved APIs only.

    After verification succeeds, `bio_verified_at` is permanently stored so the creator
    can remove the code and edit their bio freely.
    """
    if account.bio_verification_status == "verified":
        return {
            "id": str(account.id),
            "bio_verification_status": "verified",
            "bio_verified_at": account.bio_verified_at.isoformat() if account.bio_verified_at else None,
            "bio_verified_method": account.bio_verified_method,
            "message": "Account is already verified. You may freely edit your bio.",
        }

    if not account.bio_verification_code:
        account.bio_verification_code = generate_bio_verification_code()
        db.commit()

    if (
        submitted_code is not None
        and submitted_code.strip()
        and normalize_verification_token(submitted_code)
        != normalize_verification_token(account.bio_verification_code)
    ):
        return {
            "id": str(account.id),
            "bio_verification_status": account.bio_verification_status,
            "status": "code_mismatch",
            "message": "The entered code does not match the verification code assigned to this account.",
        }

    if account.platform != SocialPlatform.YOUTUBE.value:
        return {
            "id": str(account.id),
            "bio_verification_status": account.bio_verification_status,
            "status": "pending_api_approval",
            "message": (
                f"Automated bio verification for {account.platform} requires approved platform API permissions. "
                "Keep the code anywhere in your bio for review or contact support for manual verification."
            ),
        }

    ref = account.platform_account_id or account.handle or account.channel_url or ""
    info = fetch_youtube_channel_bio(ref)
    if not info.ok:
        return {
            "id": str(account.id),
            "bio_verification_status": account.bio_verification_status,
            "status": info.status,
            "message": info.error or "Unable to fetch YouTube channel bio.",
        }

    description = info.description or ""
    if not bio_contains_verification_code(description, account.bio_verification_code):
        account.bio_verification_status = "failed"
        db.commit()
        return {
            "id": str(account.id),
            "bio_verification_status": "failed",
            "status": "code_not_found",
            "message": (
                f"Code '{account.bio_verification_code}' was not found anywhere in the YouTube channel bio yet."
            ),
        }

    now = datetime.now(UTC)
    account.bio_verification_status = "verified"
    account.bio_verified_at = now
    account.bio_verified_method = "youtube_data_api"
    if info.channel_id and not account.platform_account_id.startswith("UC"):
        account.platform_account_id = info.channel_id

    record_audit_log(
        db,
        action="creator.social_account_bio_verified",
        resource_type="social_account",
        resource_id=account.id,
        actor_user_id=actor_user_id,
        actor_role="creator",
        metadata={"platform": account.platform, "method": "youtube_data_api"},
        ip_address=ip_address,
    )
    db.commit()
    return {
        "id": str(account.id),
        "bio_verification_status": "verified",
        "bio_verified_at": now.isoformat(),
        "bio_verified_method": "youtube_data_api",
        "message": "Account ownership verified. You can now remove the code and update your bio.",
    }


def sync_submission_ownership_and_stats(
    db: Session,
    *,
    submission: VideoSubmission,
    actor_user_id: UUID | None = None,
    ip_address: str | None = None,
) -> dict:
    """Check submitted video owner against creator's verified social account and save stats.

    Inserts append-only snapshots (`views`, `likes`, `comments`) with NULL preserved for missing values.
    Never scrapes web pages or fabricates counts.
    """
    now = datetime.now(UTC)
    latest_version = max(submission.versions, key=lambda v: v.version_number, default=None)
    if latest_version is None or not latest_version.platform_video_id:
        submission.ownership_status = "unavailable"
        submission.last_stats_sync_at = now
        submission.last_stats_sync_status = "missing_video_id"
        db.commit()
        return {
            "submission_id": str(submission.id),
            "ownership_status": "unavailable",
            "stats_sync_status": "missing_video_id",
            "metrics_ingested": 0,
        }

    if submission.platform != SocialPlatform.YOUTUBE.value:
        submission.ownership_status = "pending_api_credentials"
        submission.last_stats_sync_at = now
        submission.last_stats_sync_status = "pending_api_approval"
        db.commit()
        return {
            "submission_id": str(submission.id),
            "ownership_status": "pending_api_credentials",
            "stats_sync_status": "pending_api_approval",
            "metrics_ingested": 0,
            "message": f"Automated ownership and stats sync for {submission.platform} requires approved API credentials.",
        }

    stats = fetch_youtube_video_details_and_stats(latest_version.platform_video_id)
    if not stats.ok:
        status_label = "pending_api_credentials" if stats.status == "unconfigured" else "unavailable"
        submission.ownership_status = status_label
        submission.last_stats_sync_at = now
        submission.last_stats_sync_status = stats.status
        db.commit()
        return {
            "submission_id": str(submission.id),
            "ownership_status": status_label,
            "stats_sync_status": stats.status,
            "metrics_ingested": 0,
            "message": stats.error,
        }

    # Check link ownership against creator's verified YouTube social accounts
    verified_accounts = db.scalars(
        select(SocialAccount).where(
            SocialAccount.creator_user_id == submission.creator_user_id,
            SocialAccount.platform == SocialPlatform.YOUTUBE.value,
            SocialAccount.bio_verification_status == "verified",
        )
    ).all()
    submission.owner_channel_id = stats.channel_id
    if not verified_accounts:
        submission.ownership_status = "no_verified_account"
    elif any(acc.platform_account_id == stats.channel_id for acc in verified_accounts):
        submission.ownership_status = "verified_owner"
    else:
        submission.ownership_status = "owner_mismatch"

    # Append-only metric snapshots (views, likes, comments; missing stay NULL)
    ingested = 0
    for metric_name, val in (
        ("views", stats.views),
        ("likes", stats.likes),
        ("comments", stats.comments),
    ):
        obs = MetricObservationInput(
            platform=SocialPlatform.YOUTUBE,
            platform_video_id=latest_version.platform_video_id,
            metric_name=metric_name,
            metric_value=val,
            captured_at=now,
            provider="youtube_data_api",
            verification_status=(
                MetricVerificationStatus.API_VERIFIED
                if val is not None
                else MetricVerificationStatus.UNAVAILABLE
            ),
            authorization_source="youtube_api_key",
        )
        _snap, created = ingest_metric_snapshot(
            db, submission_id=submission.id, observation=obs
        )
        if created:
            ingested += 1

    submission.last_stats_sync_at = now
    submission.last_stats_sync_status = "ok"

    record_audit_log(
        db,
        action="submission.ownership_and_stats_synced",
        resource_type="video_submission",
        resource_id=submission.id,
        actor_user_id=actor_user_id,
        organization_id=submission.organization_id,
        metadata={
            "ownership_status": submission.ownership_status,
            "owner_channel_id": stats.channel_id,
            "metrics_ingested": ingested,
        },
        ip_address=ip_address,
    )
    enqueue_outbox_event(
        db,
        aggregate_type="video_submission",
        aggregate_id=submission.id,
        event_type="submission.metrics_synced",
        payload={
            "submission_id": str(submission.id),
            "platform": submission.platform,
            "platform_video_id": latest_version.platform_video_id,
            "ownership_status": submission.ownership_status,
            "metrics_ingested": ingested,
        },
    )
    db.commit()

    return {
        "submission_id": str(submission.id),
        "ownership_status": submission.ownership_status,
        "owner_channel_id": stats.channel_id,
        "stats_sync_status": "ok",
        "metrics_ingested": ingested,
        "views": float(stats.views) if stats.views is not None else None,
        "likes": float(stats.likes) if stats.likes is not None else None,
        "comments": float(stats.comments) if stats.comments is not None else None,
    }
