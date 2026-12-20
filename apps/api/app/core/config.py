from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "SLASH"
    app_version: str = "0.1.0"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # Origins & CORS (strictly allowlisted)
    app_web_url: str = "http://localhost:3000"
    cors_allowed_origins: str = "http://localhost:3000"

    # Database
    database_url: str = "postgresql+psycopg://slash_app:change_me@localhost:5432/slash"
    migration_database_url: str | None = None
    db_echo: bool = False

    # Redis & Celery
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # Authentication
    supabase_url: str | None = None
    supabase_jwt_secret: str | None = None
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_issuer: str | None = None

    jwt_secret_key: str = "dev-only-insecure-secret-change-before-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 14

    session_cookie_name: str = "slash_session"
    session_cookie_secure: bool = False
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # Credential encryption (social OAuth tokens at rest)
    credential_encryption_key: str | None = None
    credential_encryption_key_version: str = "v1"

    # Invitation-only admin bootstrap
    admin_invite_bootstrap_secret: str | None = None

    # Rate limits
    rate_limit_per_minute: int = Field(default=120, ge=1)
    auth_rate_limit_per_minute: int = Field(default=20, ge=1)

    # Email provider
    email_provider: Literal["unconfigured", "smtp", "resend"] = "unconfigured"
    email_from_address: str = ""
    email_from_name: str = "SLASH"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = True
    resend_api_key: str = ""

    # Google OAuth 2.0 (Sign in with Google)
    google_oauth_enabled: bool = False
    google_oauth_client_id: str = ""
    google_oauth_client_secret: str = ""
    google_oauth_redirect_uri: str = "http://127.0.0.1:8000/api/v1/auth/google/callback"

    # Social provider integration gates (default disabled until approved)
    youtube_integration_enabled: bool = False
    youtube_api_key: str = ""
    youtube_oauth_client_id: str = ""
    youtube_oauth_client_secret: str = ""
    youtube_oauth_redirect_uri: str = ""

    tiktok_integration_enabled: bool = False
    tiktok_client_key: str = ""
    tiktok_client_secret: str = ""
    tiktok_oauth_redirect_uri: str = ""

    instagram_integration_enabled: bool = False
    instagram_app_id: str = ""
    instagram_app_secret: str = ""
    instagram_oauth_redirect_uri: str = ""

    # Microsoft Fabric analytics export
    fabric_export_enabled: bool = False
    dashboard_allow_demo_data: bool = False
    fabric_tenant_id: str = ""
    fabric_client_id: str = ""
    fabric_client_secret: str = ""
    fabric_workspace_name: str = "SLASH_DE"
    fabric_workspace_id: str = ""
    fabric_lakehouse_name: str = "SLASH_Lakehouse"
    fabric_lakehouse_id: str = ""
    fabric_onelake_base_url: str = ""

    # Legal & launch blockers (read by release check & admin health)
    legal_privacy_policy_approved: bool = False
    legal_terms_approved: bool = False
    custom_domain_verified: bool = False
    tls_certificate_verified: bool = False
    favicon_approved_asset_installed: bool = False
    attribution_requirements_verified: bool = False
    legal_entity_name: str = ""
    legal_contact_email: str = ""
    legal_jurisdiction: str = ""
    data_retention_policy_approved: bool = False

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]
        return [o for o in origins if o != "*"]

    @property
    def effective_migration_url(self) -> str:
        return self.migration_database_url or self.database_url

    @field_validator("jwt_secret_key")
    @classmethod
    def check_secret_not_empty(cls, value: str) -> str:
        if not value or len(value.strip()) < 16:
            raise ValueError("JWT_SECRET_KEY must be at least 16 characters")
        return value

    def assert_production_safety(self) -> None:
        """Fail fast in production when required security configs are missing or default."""
        if self.app_env != "production":
            return
        if "dev-only-insecure" in self.jwt_secret_key or "REPLACE_" in self.jwt_secret_key:
            raise RuntimeError("Unsafe JWT_SECRET_KEY configured for production")
        if not self.credential_encryption_key:
            raise RuntimeError("CREDENTIAL_ENCRYPTION_KEY is required in production")
        if not self.session_cookie_secure:
            raise RuntimeError("SESSION_COOKIE_SECURE must be true in production")
        if not self.cors_origins_list:
            raise RuntimeError("CORS_ALLOWED_ORIGINS must define explicit origins in production")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
