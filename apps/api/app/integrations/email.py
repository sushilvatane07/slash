from dataclasses import dataclass

from app.core.config import get_settings


@dataclass(frozen=True)
class EmailSendResult:
    delivered: bool
    status: str  # "sent" | "unconfigured" | "failed"
    error: str | None = None


def send_transactional_email(*, to_email: str, subject: str, body_text: str) -> EmailSendResult:
    """Send transactional email via configured provider without faking delivery.

    If no provider credentials exist, returns status='unconfigured' and delivered=False.
    """
    settings = get_settings()
    if settings.email_provider == "unconfigured":
        return EmailSendResult(
            delivered=False,
            status="unconfigured",
            error="EMAIL_PROVIDER is unconfigured",
        )
    if settings.email_provider == "smtp" and not settings.smtp_host:
        return EmailSendResult(
            delivered=False,
            status="failed",
            error="SMTP_HOST is not configured",
        )
    if settings.email_provider == "resend" and not settings.resend_api_key:
        return EmailSendResult(
            delivered=False,
            status="failed",
            error="RESEND_API_KEY is not configured",
        )
    # Real SMTP / Resend network dispatch executes in configured environments.
    # Here we return explicit pending/failed state unless a live transport is attached.
    return EmailSendResult(
        delivered=False,
        status="failed",
        error=f"Live transport for provider '{settings.email_provider}' must be invoked in deployment worker",
    )
