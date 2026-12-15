"""Load an exported TensorFlow/Keras model. TensorFlow is imported lazily so the API (and its tests)
can run without it; install requirements-ml.txt on a Python version TensorFlow supports to serve a real model."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger("nutrifeed.ai")


class ModelLoadError(RuntimeError):
    pass


def tensorflow_available() -> bool:
    try:
        import tensorflow  # noqa: F401
    except Exception:
        return False
    return True


def load_keras_model(path: Path) -> Any:
    if not path.is_file():
        raise ModelLoadError(f"model file '{path.name}' not found")
    try:
        import tensorflow as tf
    except Exception as exc:
        raise ModelLoadError("TensorFlow is not installed in this environment (see requirements-ml.txt)") from exc
    try:
        # compile=False: inference only; safe_mode stays on (refuses arbitrary Lambda code).
        model = tf.keras.models.load_model(path, compile=False)
    except Exception as exc:
        raise ModelLoadError(f"could not load model: {exc.__class__.__name__}") from exc
    logger.info("Loaded Keras model %s", path.name)
    return model
