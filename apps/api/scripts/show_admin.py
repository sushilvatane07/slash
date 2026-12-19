
"""Local administrator listing CLI."""

import sys

from sqlalchemy import select

from app.db.session import get_session_factory
from app.models.enums import UserRole
from app.models.identity import User


def main() -> int:
    session_local = get_session_factory()

    with session_local() as db:
        admins = db.scalars(
            select(User)
            .where(User.role == UserRole.ADMIN.value)
            .order_by(User.email.asc())
        ).all()

        if not admins:
            print("No administrator accounts found.")
            return 0

        print("\n========== ADMINISTRATOR LIST ==========\n")
        print(f"Total administrators: {len(admins)}\n")

        for index, admin in enumerate(admins, start=1):
            print(f"Admin #{index}")
            print(f"  ID:         {admin.id}")
            print(f"  Email:      {admin.email}")
            print(f"  Status:     {admin.status}")
            print(f"  Created:    {admin.created_at}")
            print("-" * 45)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
