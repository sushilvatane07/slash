
"""Interactive local administrator deletion CLI."""

import sys

from sqlalchemy import select

from app.db.session import get_session_factory
from app.models.enums import UserRole
from app.models.identity import User
from app.services.audit import record_audit_log


def main() -> int:
    email = input("Admin email to delete: ").strip().lower()

    if not email or "@" not in email:
        print("Error: enter a valid email address.", file=sys.stderr)
        return 1

    session_local = get_session_factory()

    with session_local() as db:
        admin = db.scalar(
            select(User).where(User.email == email)
        )

        if admin is None:
            print(f"Error: no account found for {email}.", file=sys.stderr)
            return 1

        if admin.role != UserRole.ADMIN.value:
            print("Error: this account is not an administrator.",
                  file=sys.stderr)
            return 1

        print("\nAdministrator found:")
        print(f"ID: {admin.id}")
        print(f"Email: {admin.email}")
        print(f"Status: {admin.status}")

        confirmation = input(
            "\nType DELETE to confirm deletion: "
        ).strip()

        if confirmation != "DELETE":
            print("Deletion cancelled.")
            return 1

        admin_id = admin.id
        admin_email = admin.email

        record_audit_log(
            db,
            action="auth.admin_deleted",
            resource_type="user",
            resource_id=admin_id,
            actor_user_id=None,
            actor_role="SYSTEM",
        )

        db.delete(admin)
        db.commit()

        print(f"\nAdmin account deleted successfully: {admin_email}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
