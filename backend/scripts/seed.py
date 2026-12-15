"""Seed the food catalogue and nutrition categories (idempotent).

    python -m scripts.seed
"""

from app.database.session import session_scope
from app.services.seed_service import seed_all

if __name__ == "__main__":
    with session_scope() as db:
        result = seed_all(db)
    print("Seed complete:", result)
