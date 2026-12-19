from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import enforce_rate_limit
from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.models.identity import User
from app.permissions.dependencies import AuthenticatedUser, get_current_user
from app.schemas.auth import (
    AdminBootstrapRequest,
    AuthSessionResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserSummaryResponse,
    VerifyEmailRequest,
)
from app.services.audit import record_audit_log
from app.services.auth_service import (
    authenticate_user,
    bootstrap_admin,
    build_user_summary,
    register_user,
    request_password_reset,
    reset_password_with_token,
    verify_email_token,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


def _set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        path="/",
    )


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a creator or agency account (18+ required)",
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    enforce_rate_limit(request, scope="auth")
    settings = get_settings()
    user, token, _role, email_status = register_user(
        db,
        payload,
        ip_address=_client_ip(request),
    )
    _set_session_cookie(response, token)
    return AuthSessionResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_access_token_expire_minutes,
        user=build_user_summary(db, user),
        verification_email_status=email_status,
    )


@router.post("/login", response_model=AuthSessionResponse, summary="Sign in with email and password")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    enforce_rate_limit(request, scope="auth")
    settings = get_settings()
    user, token = authenticate_user(db, payload, ip_address=_client_ip(request))
    _set_session_cookie(response, token)
    return AuthSessionResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_access_token_expire_minutes,
        user=build_user_summary(db, user),
    )


@router.post("/logout", response_model=MessageResponse, summary="Sign out and clear session cookie")
def logout(
    request: Request,
    response: Response,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    settings = get_settings()
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    record_audit_log(
        db,
        action="auth.logout",
        resource_type="user",
        resource_id=current_user.id,
        actor_user_id=current_user.id,
        actor_role=current_user.role.value,
        ip_address=_client_ip(request),
    )
    db.commit()
    return MessageResponse(message="Signed out")


@router.get("/me", response_model=UserSummaryResponse, summary="Get current authenticated user")
def get_me(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserSummaryResponse:
    user = db.get(User, current_user.id)
    assert user is not None
    return build_user_summary(db, user)


@router.post("/verify-email", response_model=MessageResponse, summary="Verify email with token")
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    enforce_rate_limit(request, scope="auth")
    verify_email_token(db, payload.token, ip_address=_client_ip(request))
    return MessageResponse(message="Email verified")


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    summary="Request password reset token (non-enumerating)",
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    enforce_rate_limit(request, scope="auth")
    email_status = request_password_reset(db, payload.email, ip_address=_client_ip(request))
    return MessageResponse(
        message="If an active account matches that email, a reset link will be processed.",
        email_delivery_status=email_status,
    )


@router.post("/reset-password", response_model=MessageResponse, summary="Reset password with token")
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    enforce_rate_limit(request, scope="auth")
    reset_password_with_token(
        db,
        payload.token,
        payload.new_password,
        ip_address=_client_ip(request),
    )
    return MessageResponse(message="Password updated")


@router.post(
    "/admin/bootstrap",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invitation-only administrator bootstrap",
)
def admin_bootstrap(
    payload: AdminBootstrapRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    enforce_rate_limit(request, scope="auth")
    settings = get_settings()
    admin, token = bootstrap_admin(db, payload, ip_address=_client_ip(request))
    _set_session_cookie(response, token)
    return AuthSessionResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_access_token_expire_minutes,
        user=build_user_summary(db, admin),
    )


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


@router.post("/change-password", response_model=MessageResponse, summary="Change own password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    user = db.get(User, current_user.id)
    if user is None or not user.password_hash:
        raise AppError(
            code="invalid_credentials",
            message="Password change is unavailable for this account type",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if not verify_password(payload.current_password, user.password_hash):
        raise AppError(
            code="invalid_credentials",
            message="Current password is incorrect",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    user.password_hash = hash_password(payload.new_password)
    record_audit_log(
        db,
        action="auth.password_changed",
        resource_type="user",
        resource_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role,
        ip_address=_client_ip(request),
    )
    db.commit()
    return MessageResponse(message="Password updated")
