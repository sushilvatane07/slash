"""Production release gate checker for SLASH.

Exits non-zero if any mandatory legal, domain, TLS, favicon, or security
environment configuration is missing or still set to false/default.
"""
import os
import sys

REQUIRED_TRUE_FLAGS = (
    "LEGAL_PRIVACY_POLICY_APPROVED",
    "LEGAL_TERMS_APPROVED",
    "CUSTOM_DOMAIN_VERIFIED",
    "TLS_CERTIFICATE_VERIFIED",
    "FAVICON_APPROVED_ASSET_INSTALLED",
    "ATTRIBUTION_REQUIREMENTS_VERIFIED",
    "DATA_RETENTION_POLICY_APPROVED",
    "SESSION_COOKIE_SECURE",
)

REQUIRED_NON_EMPTY = (
    "LEGAL_ENTITY_NAME",
    "LEGAL_CONTACT_EMAIL",
    "LEGAL_JURISDICTION",
    "DATABASE_URL",
    "CREDENTIAL_ENCRYPTION_KEY",
    "JWT_SECRET_KEY",
    "APP_WEB_URL",
)


def main() -> int:
    blockers: list[str] = []

    for key in REQUIRED_TRUE_FLAGS:
        val = os.getenv(key, "").strip().lower()
        if val != "true":
            blockers.append(f"{key} must be 'true' (currently: {val or 'unset'})")

    for key in REQUIRED_NON_EMPTY:
        val = os.getenv(key, "").strip()
        if not val or "REPLACE_" in val or "dev-only-insecure" in val:
            blockers.append(f"{key} is missing or uses a placeholder value")

    if blockers:
        print("PRODUCTION RELEASE BLOCKED. Unresolved launch blockers:")
        for item in blockers:
            print(f"  - {item}")
        return 1

    print("All automated environment launch gates passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
