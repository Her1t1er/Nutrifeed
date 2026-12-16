"""SQLAlchemy models. Importing this package registers every table on ``Base.metadata``."""

from app.models import ai_model, audit, child, consent, enums, food, meal, nutrition, recognition, user  # noqa: F401
