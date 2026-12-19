"""Google OAuth 2.0 flows: Sign in with Google & authorized YouTube Analytics connect.

Security guarantees:
- Strict CSRF `state` validation via constant-time comparison against HttpOnly cookie.
- Client secrets and OAuth access/refresh tokens never reach frontend JavaScript.
- YouTube tokens encrypted at rest via Fernet (`CredentialCipher`) in `api_connections`.
- Sign in with Google never grants or escalates `admin` privileges.
- All endpoints fail honestly (503) when Google OAuth2 credentials are unconfigured.
"""

import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import CredentialCipher, constant_time_equals, create_access_token
from app.db.session import get_db
from app.models.enums import SocialAuthStatus, SocialPlatform, UserRole, UserStatus
from app.models.identity import ApiConnection, SocialAccount, User
from app.permissions.dependencies import AuthenticatedUser, require_roles
from app.services.audit import enqueue_outbox_event, record_audit_log

router = APIRouter(tags=["google-oauth2"])

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
YOUTUBE_READ_SCOPES = (
    "https://www.googleapis.com/auth/youtube.readonly "
    "https://www.googleapis.com/auth/yt-analytics.readonly"
)
OAUTH_STATE_COOKIE = "slash_oauth_state"
YT_STATE_COOKIE = "slash_yt_oauth_state"


def _is_google_login_configured() -> bool:
    settings = get_settings()
    return bool(
        settings.google_oauth_enabled
        and settings.google_oauth_client_id
        and settings.google_oauth_client_secret
    )


def _is_youtube_oauth_configured() -> bool:
    settings = get_settings()
    return bool(
        settings.youtube_integration_enabled
        and settings.youtube_oauth_client_id
        and settings.youtube_oauth_client_secret
        and settings.youtube_oauth_redirect_uri
        and settings.credential_encryption_key
    )


def build_google_login_url(state: str) -> str:
    settings = get_settings()
    params = {
        "client_id": settings.google_oauth_client_id,
        "redirect_uri": settings.google_oauth_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def build_youtube_connect_url(state: str) -> str:
    settings = get_settings()
    params = {
        "client_id": settings.youtube_oauth_client_id,
        "redirect_uri": settings.youtube_oauth_redirect_uri,
        "response_type": "code",
        "scope": YOUTUBE_READ_SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


@router.get("/auth/google/status", summary="Check whether Google OAuth2 sign-in is enabled")
def google_oauth_status() -> dict:
    return {
        "enabled": _is_google_login_configured(),
        "provider": "google_oauth2",
        "status": "configured" if _is_google_login_configured() else "unconfigured",
    }


@router.get("/auth/google/login", summary="Begin Google OAuth2 sign-in flow")
def google_oauth_login() -> Response:
    if not _is_google_login_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth2 sign-in is not configured in this environment",
        )
    settings = get_settings()
    state = secrets.token_urlsafe(32)
    redirect = RedirectResponse(url=build_google_login_url(state), status_code=302)
    redirect.set_cookie(
        key=OAUTH_STATE_COOKIE,
        value=state,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        max_age=300,
        path="/",
    )
    return redirect


@router.get("/auth/google/callback", summary="Complete Google OAuth2 sign-in callback")
def google_oauth_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
) -> Response:
    settings = get_settings()
    if error or not code or not state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google OAuth2 authorization failed or was cancelled",
        )
    if not _is_google_login_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth2 sign-in is not configured",
        )

    expected_state = request.cookies.get(OAUTH_STATE_COOKIE)
    if not expected_state or not constant_time_equals(expected_state, state):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OAuth2 state token",
        )

    try:
        with httpx.Client(timeout=10.0) as http:
            token_res = http.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.google_oauth_client_id,
                    "client_secret": settings.google_oauth_client_secret,
                    "redirect_uri": settings.google_oauth_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_res.raise_for_status()
            access_token = token_res.json().get("access_token")
            if not access_token:
                raise HTTPException(status_code=502, detail="Google token exchange returned no access token")

            info_res = http.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            info_res.raise_for_status()
            info = info_res.json()
    except httpx.HTTPError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to communicate with Google OAuth2 provider",
        )

    email = str(info.get("email", "")).strip().lower()
    if not email or info.get("email_verified") is not True:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Google account email must be verified",
        )

    now = datetime.now(UTC)
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        # New OAuth users default strictly to 'creator'; never escalate to 'admin'
        user = User(
            email=email,
            password_hash=None,
            role=UserRole.CREATOR.value,
            status=UserStatus.ACTIVE.value,
            email_verified_at=now,
            confirmed_adult_18_plus=False,
            last_login_at=now,
        )
        db.add(user)
        db.flush()
        enqueue_outbox_event(
            db,
            aggregate_type="user",
            aggregate_id=user.id,
            event_type="user.registered_google_oauth",
            payload={"user_id": str(user.id), "role": user.role},
        )
        target_path = "/onboarding"
    else:
        if user.status != UserStatus.ACTIVE.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is disabled or pending deletion",
            )
        user.last_login_at = now
        if user.email_verified_at is None:
            user.email_verified_at = now
        target_path = (
            "/admin/dashboard"
            if user.role == UserRole.ADMIN.value
            else "/agency/dashboard"
            if user.role == UserRole.AGENCY.value
            else "/creator/dashboard"
        )

    record_audit_log(
        db,
        action="auth.google_oauth_login",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    jwt_token = create_access_token(user.id, role=user.role)
    redirect = RedirectResponse(url=f"{settings.app_web_url.rstrip('/')}{target_path}", status_code=302)
    redirect.delete_cookie(key=OAUTH_STATE_COOKIE, path="/")
    redirect.set_cookie(
        key=settings.session_cookie_name,
        value=jwt_token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        path="/",
    )
    return redirect


@router.get("/integrations/youtube/connect", summary="Start read-only YouTube OAuth2 connection")
def youtube_oauth_connect(
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
) -> Response:
    if not _is_youtube_oauth_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="YouTube OAuth2 integration requires approved client credentials and CREDENTIAL_ENCRYPTION_KEY",
        )
    settings = get_settings()
    nonce = secrets.token_urlsafe(24)
    state = f"{current_user.id}:{nonce}"
    redirect = RedirectResponse(url=build_youtube_connect_url(state), status_code=302)
    redirect.set_cookie(
        key=YT_STATE_COOKIE,
        value=state,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite="lax",
        max_age=300,
        path="/",
    )
    return redirect


@router.get("/integrations/youtube/callback", summary="Complete YouTube OAuth2 and encrypt tokens")
def youtube_oauth_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    current_user: AuthenticatedUser = Depends(require_roles(UserRole.CREATOR)),
    db: Session = Depends(get_db),
) -> Response:
    settings = get_settings()
    if error or not code or not state:
        raise HTTPException(status_code=400, detail="YouTube authorization failed or was cancelled")
    if not _is_youtube_oauth_configured():
        raise HTTPException(status_code=503, detail="YouTube OAuth2 integration is not configured")

    expected = request.cookies.get(YT_STATE_COOKIE)
    if (
        not expected
        or not constant_time_equals(expected, state)
        or not state.startswith(f"{current_user.id}:")
    ):
        raise HTTPException(status_code=400, detail="Invalid YouTube OAuth2 state")

    try:
        with httpx.Client(timeout=10.0) as http:
            token_res = http.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.youtube_oauth_client_id,
                    "client_secret": settings.youtube_oauth_client_secret,
                    "redirect_uri": settings.youtube_oauth_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            token_res.raise_for_status()
            tok = token_res.json()
            access_tok = tok.get("access_token")
            refresh_tok = tok.get("refresh_token")
            expires_in = int(tok.get("expires_in", 3600))
            if not access_tok:
                raise HTTPException(status_code=502, detail="No access token returned by Google")
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Failed to exchange YouTube OAuth2 code")

    cipher = CredentialCipher()
    now = datetime.now(UTC)

    social = db.scalar(
        select(SocialAccount).where(
            SocialAccount.creator_user_id == current_user.id,
            SocialAccount.platform == SocialPlatform.YOUTUBE.value,
        )
    )
    if social is None:
        social = SocialAccount(
            creator_user_id=current_user.id,
            platform=SocialPlatform.YOUTUBE.value,
            platform_account_id=f"pending:{current_user.id}",
            authorization_status=SocialAuthStatus.CONNECTED.value,
            scopes=YOUTUBE_READ_SCOPES.split(),
            connected_at=now,
            last_refreshed_at=now,
        )
        db.add(social)
        db.flush()
    else:
        social.authorization_status = SocialAuthStatus.CONNECTED.value
        social.scopes = YOUTUBE_READ_SCOPES.split()
        social.connected_at = now
        social.last_refreshed_at = now

    db.add(
        ApiConnection(
            social_account_id=social.id,
            provider=SocialPlatform.YOUTUBE.value,
            encrypted_access_token=cipher.encrypt(access_tok),
            encrypted_refresh_token=cipher.encrypt(refresh_tok) if refresh_tok else None,
            key_version=settings.credential_encryption_key_version,
            token_expires_at=now + timedelta(seconds=expires_in),
            status=SocialAuthStatus.CONNECTED.value,
            last_success_at=now,
        )
    )
    record_audit_log(
        db,
        action="integration.youtube_oauth_connected",
        resource_type="social_account",
        resource_id=social.id,
        actor_user_id=current_user.id,
        actor_role=current_user.role.value,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()

    redirect = RedirectResponse(
        url=f"{settings.app_web_url.rstrip('/')}/creator/social-accounts?connected=youtube",
        status_code=302,
    )
    redirect.delete_cookie(key=YT_STATE_COOKIE, path="/")
    return redirect
