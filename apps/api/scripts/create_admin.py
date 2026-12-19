"""Interactive local administrator bootstrap CLI (invitation-only)."""

import getpass
import sys
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import get_session_factory
from app.models.enums import UserRole, UserStatus
from app.models.identity import User
from app.services.audit import record_audit_log


def main() -> int:
    email = input("Admin email: ").strip().lower()
    if not email or "@" not in email:
        print("Error: enter a valid email address.", file=sys.stderr)
        return 1

    password = getpass.getpass("Admin password (minimum 12 characters): ")
    if len(password) < 12:
        print("Error: password must be at least 12 characters.", file=sys.stderr)
        return 1

    confirm = getpass.getpass("Confirm admin password: ")
    if password != confirm:
        print("Error: passwords do not match.", file=sys.stderr)
        return 1

    session_local = get_session_factory()
    with session_local() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing is not None:
            print(f"Error: account already exists for {email} (role={existing.role}).", file=sys.stderr)
            return 1

        now = datetime.now(UTC)
        admin = User(
            email=email,
            password_hash=hash_password(password),
            role=UserRole.ADMIN.value,
            status=UserStatus.ACTIVE.value,
            email_verified_at=now,
            confirmed_adult_18_plus=True,
            confirmed_adult_at=now,
            policy_acknowledged_at=now,
            policy_version="admin-invite",
        )
        db.add(admin)
        db.flush()
        record_audit_log(
            db,
            action="auth.admin_bootstrapped",
            resource_type="user",
            resource_id=admin.id,
            actor_user_id=admin.id,
            actor_role=admin.role,
        )
        db.commit()
        print(f"Admin account created: {admin.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
