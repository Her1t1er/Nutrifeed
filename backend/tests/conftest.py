"""Test fixtures: in-memory SQLite, temporary storage, deterministic fake recognizers.

Tests never need TensorFlow or a trained model: recognition uses either the labelled development mock or
a FixedRecognizer that returns chosen probabilities.
"""

from __future__ import annotations

import io
import os
import uuid
from datetime import date, timedelta

os.environ.update({
    "ENVIRONMENT": "test",
    "SECRET_KEY": "test-secret-key-that-is-long-enough-1234567890",
    "DATABASE_URL": "sqlite://",
    "RATE_LIMIT_ENABLED": "false",
    "AI_ALLOW_MOCK": "true",
    "CELERY_BROKER_URL": "",
    "CORS_ORIGINS": "http://localhost:5173",
})

import numpy as np  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402,F401
from app.ai.model_registry import registry  # noqa: E402
from app.ai.prediction import Recognizer  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import configure_engine, session_factory  # noqa: E402
from app.models.enums import ModelTaskType, UserRole  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.seed_service import seed_all  # noqa: E402
from app.utils.file_storage import get_storage  # noqa: E402

API = "/api/v1"
PASSWORD = "Str0ng-pass!"


class FixedRecognizer(Recognizer):
    """Returns preset probabilities, like a trained model would."""

    def __init__(self, probs: dict[str, float], task_type=ModelTaskType.SINGLE_LABEL, threshold=None,
                 version="test-model-1"):
        self.class_labels = list(probs)
        self._probs = np.array(list(probs.values()))
        self.task_type, self.multi_label_threshold, self.version = task_type, threshold, version
        self.calls = 0

    def predict_probabilities(self, image_bytes: bytes):
        self.calls += 1
        return self._probs


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("MODEL_DIR", str(tmp_path / "models"))
    (tmp_path / "models").mkdir()
    get_settings.cache_clear()
    get_storage.cache_clear()
    engine = configure_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with session_factory()() as db:
        seed_all(db)
        db.commit()
    registry.reset()
    limiter.reset()
    yield
    registry.reset()
    # in-memory database: disposing the engine discards it
    engine.dispose()
    get_settings.cache_clear()
    get_storage.cache_clear()


@pytest.fixture
def db():
    with session_factory()() as session:
        yield session


@pytest.fixture
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c


def register(client, role="parent", email=None, lang="en", name="Test User"):
    email = email or f"{role}-{uuid.uuid4().hex[:8]}@example.org"
    r = client.post(f"{API}/auth/register", json={"full_name": name, "email": email, "password": PASSWORD,
                                                  "role": role, "preferred_language": lang})
    assert r.status_code == 201, r.text
    body = r.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body


@pytest.fixture
def parent(client):
    headers, body = register(client, "parent")
    return headers


@pytest.fixture
def admin_headers(client):
    with session_factory()() as s:
        s.add(User(full_name="Admin", email="admin@example.org", password_hash=hash_password(PASSWORD),
                   role=UserRole.ADMIN))
        s.commit()
    r = client.post(f"{API}/auth/login", json={"email": "admin@example.org", "password": PASSWORD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_child(client, headers, months_old=36, name="Keza"):
    dob = date.today() - timedelta(days=int(months_old * 30.5))
    r = client.post(f"{API}/children", json={"display_name": name, "date_of_birth": dob.isoformat()},
                    headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def image_bytes(fmt="JPEG", size=(320, 240), seed=0) -> bytes:
    """A textured photo-like image (passes brightness/sharpness checks)."""
    rng = np.random.default_rng(seed)
    base = rng.integers(40, 220, (size[1] // 8, size[0] // 8, 3), dtype=np.uint8)
    img = Image.fromarray(base).resize(size, Image.Resampling.NEAREST)
    noise = rng.integers(-25, 25, (size[1], size[0], 3))
    arr = np.clip(np.asarray(img, dtype=np.int16) + noise, 0, 255).astype(np.uint8)
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format=fmt)
    return buf.getvalue()


def upload(client, headers, child_id, data=None, filename="meal.jpg", content_type="image/jpeg", **form):
    data = data if data is not None else image_bytes()
    return client.post(f"{API}/meals/analyze", headers=headers,
                       files={"image": (filename, data, content_type)},
                       data={"child_id": child_id, "meal_type": "lunch", **form})


def foods_by_code(client, headers) -> dict[str, dict]:
    return {f["code"]: f for f in client.get(f"{API}/foods", headers=headers).json()}


def use_recognizer(recognizer: Recognizer) -> None:
    """Serve predictions from `recognizer` (as if it were the deployed model)."""
    registry._mock = recognizer  # the registry falls back to this when no model version is active
