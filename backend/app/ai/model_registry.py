"""Holds the loaded production model in memory and keeps it in step with the active ``model_versions`` row.

The model is loaded once (at start-up or after a deployment/rollback), never per request. Each worker
process checks the active version id on use, so a deployment made through one worker is picked up by all.
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.model_config import RUNTIME_BROWSER, ModelConfigError, default_class_labels, load_model_config
from app.ai.model_loader import ModelLoadError, load_keras_model
from app.ai.prediction import BrowserRecognizer, KerasRecognizer, MockRecognizer, Recognizer
from app.core.config import get_settings
from app.models.ai_model import ModelVersion

logger = logging.getLogger("nutrifeed.ai")

Loader = Callable[[ModelVersion], Recognizer]


def keras_loader(version: ModelVersion) -> Recognizer:
    model_dir = (get_settings().model_dir / version.artifact_path).resolve()
    try:
        config = load_model_config(model_dir)
    except ModelConfigError as exc:
        raise ModelLoadError(str(exc)) from exc
    if list(config.class_labels) != list(version.class_labels):
        raise ModelLoadError("model_config.json class labels differ from the registered model version")
    model = load_keras_model(model_dir / config.model_file)
    return KerasRecognizer(model, config)


@dataclass
class RegistryStatus:
    available: bool
    is_mock: bool
    model_version: str | None
    model_version_id: uuid.UUID | None
    message: str | None


class ModelRegistry:
    def __init__(self, loader: Loader = keras_loader):
        self.loader = loader
        self._lock = threading.Lock()
        self._recognizer: Recognizer | None = None
        self._loaded_id: uuid.UUID | None = None
        self._failed: dict[uuid.UUID, str] = {}
        self._mock: MockRecognizer | None = None

    # ------------------------------------------------------------------
    def _active_version(self, db: Session) -> ModelVersion | None:
        return db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True)))

    def load(self, version: ModelVersion) -> Recognizer:
        """Load (or reuse) a specific version. Raises ModelLoadError."""
        with self._lock:
            if self._loaded_id == version.id and self._recognizer is not None:
                return self._recognizer
            if version.runtime == RUNTIME_BROWSER:
                # Nothing to load on the server: the app downloads and runs the model.
                recognizer: Recognizer = BrowserRecognizer(version.version, list(version.class_labels),
                                                           version.task_type, version.multi_label_threshold)
            else:
                recognizer = self.loader(version)
            self._recognizer, self._loaded_id = recognizer, version.id
            self._failed.pop(version.id, None)
            logger.info("Model %s is now serving predictions", version.version)
            return recognizer

    def resolve(self, db: Session) -> tuple[Recognizer | None, ModelVersion | None, str | None]:
        """Return (recognizer, active version row, reason-if-unavailable)."""
        active = self._active_version(db)
        if active is None:
            if get_settings().ai_allow_mock:
                if self._mock is None:
                    self._mock = MockRecognizer(default_class_labels())
                return self._mock, None, None
            return None, None, "No trained food recognition model has been deployed yet."
        if active.id in self._failed:
            return None, active, self._failed[active.id]
        try:
            return self.load(active), active, None
        except ModelLoadError as exc:
            logger.error("Could not load model %s: %s", active.version, exc)
            self._failed[active.id] = "The food recognition model could not be loaded."
            return None, active, self._failed[active.id]

    def check_loadable(self, version: ModelVersion) -> None:
        """Validate a model before deployment by loading it (also warms the cache)."""
        self._failed.pop(version.id, None)
        self.load(version)

    def status(self, db: Session) -> RegistryStatus:
        recognizer, active, reason = self.resolve(db)
        return RegistryStatus(available=recognizer is not None, is_mock=bool(recognizer and recognizer.is_mock),
                              model_version=recognizer.version if recognizer else (active.version if active else None),
                              model_version_id=active.id if active else None, message=reason)

    def reset(self) -> None:
        with self._lock:
            self._recognizer, self._loaded_id, self._mock = None, None, None
            self._failed.clear()


registry = ModelRegistry()
