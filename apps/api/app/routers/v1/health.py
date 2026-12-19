from datetime import UTC, datetime

from fastapi import APIRouter

from app.core.config import get_settings
from app.db.session import check_database_health
from app.schemas.common import DependencyHealth, HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse, summary="Service liveness check")
def liveness() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service="slash-api",
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
    )


@router.get("/ready", response_model=HealthResponse, summary="Dependency readiness check")
def readiness() -> HealthResponse:
    settings = get_settings()
    db_ok, db_err = check_database_health()

    deps: dict[str, DependencyHealth] = {
        "database": DependencyHealth(
            status="ok" if db_ok else "unavailable",
            detail=db_err,
        ),
        "email": DependencyHealth(
            status="ok" if settings.email_provider != "unconfigured" else "unconfigured",
            detail=None if settings.email_provider != "unconfigured" else "Email provider not configured",
        ),
        "youtube_integration": DependencyHealth(
            status="ok"
            if settings.youtube_integration_enabled and settings.youtube_oauth_client_id
            else "unconfigured",
            detail=None
            if settings.youtube_integration_enabled and settings.youtube_oauth_client_id
            else "Pending provider credentials and approval",
        ),
        "tiktok_integration": DependencyHealth(
            status="ok"
            if settings.tiktok_integration_enabled and settings.tiktok_client_key
            else "unconfigured",
            detail=None
            if settings.tiktok_integration_enabled and settings.tiktok_client_key
            else "Pending provider credentials and approval",
        ),
        "instagram_integration": DependencyHealth(
            status="ok"
            if settings.instagram_integration_enabled and settings.instagram_app_id
            else "unconfigured",
            detail=None
            if settings.instagram_integration_enabled and settings.instagram_app_id
            else "Pending provider credentials and approval",
        ),
        "fabric_export": DependencyHealth(
            status="ok"
            if settings.fabric_export_enabled and settings.fabric_workspace_id
            else "unconfigured",
            detail=None
            if settings.fabric_export_enabled and settings.fabric_workspace_id
            else "Analytics export disabled; operational API remains active",
        ),
    }

    overall_status = "ok" if db_ok else "degraded"
    return HealthResponse(
        status=overall_status,
        service="slash-api",
        version=settings.app_version,
        environment=settings.app_env,
        timestamp=datetime.now(UTC),
        dependencies=deps,
    )
