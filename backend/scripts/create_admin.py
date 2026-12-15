"""Create an administrator account (administrators cannot self-register through the API).

    python -m scripts.create_admin --email admin@example.org --name "Platform Admin"

The password is read interactively (or from NUTRIFEED_ADMIN_PASSWORD for automated setups).
"""

import argparse
import getpass
import os
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.database.session import session_scope
from app.models.enums import UserRole
from app.models.user import User
from app.services.audit_service import record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()

    password = os.environ.get("NUTRIFEED_ADMIN_PASSWORD") or getpass.getpass("Password (min 12 characters): ")
    if len(password) < 12:
        print("Administrator passwords must have at least 12 characters.", file=sys.stderr)
        return 1
    with session_scope() as db:
        email = args.email.strip().lower()
        if db.scalar(select(User.id).where(User.email == email)):
            print("A user with this email already exists.", file=sys.stderr)
            return 1
        user = User(full_name=args.name, email=email, password_hash=hash_password(password), role=UserRole.ADMIN)
        db.add(user)
        db.flush()
        record(db, None, "user.create_admin", "user", user.id, {"via": "cli"})
    print(f"Administrator {email} created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
