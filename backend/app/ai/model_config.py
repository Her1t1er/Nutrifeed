"""Configuration that travels with every exported model (``model_config.json`` next to ``model.keras``).

Example::

    {
      "version": "mobilenetv2-2027.01.0",
      "architecture": "mobilenet_v2",
      "task_type": "single_label",          # single_label | multi_label | detection
      "input_size": 224,
      "preprocessing": "mobilenet_v2",
      "class_labels": ["ubugari", "isombe", "ibishyimbo", "ibijumba", "dodo"],
      "multi_label_threshold": null,        # required for multi_label models
      "model_file": "model.keras"
    }
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from app.ai.preprocessing import DEFAULT_INPUT_SIZE, PREPROCESSING_ID
from app.models.enums import ModelTaskType

CONFIG_FILENAME = "model_config.json"
DEFAULT_LABELS_FILE = Path(__file__).with_name("class_labels.json")


class ModelConfigError(ValueError):
    pass


@dataclass(frozen=True)
class ModelConfig:
    version: str
    class_labels: list[str]
    task_type: ModelTaskType = ModelTaskType.SINGLE_LABEL
    architecture: str = "mobilenet_v2"
    input_size: int = DEFAULT_INPUT_SIZE
    preprocessing: str = PREPROCESSING_ID
    multi_label_threshold: float | None = None
    model_file: str = "model.keras"
    extra: dict = field(default_factory=dict)

    def validate(self) -> None:
        if not self.class_labels:
            raise ModelConfigError("class_labels must not be empty")
        if len(set(self.class_labels)) != len(self.class_labels):
            raise ModelConfigError("class_labels contains duplicates")
        if self.preprocessing != PREPROCESSING_ID:
            raise ModelConfigError(f"unsupported preprocessing '{self.preprocessing}' "
                                   f"(the API implements '{PREPROCESSING_ID}')")
        if self.task_type == ModelTaskType.MULTI_LABEL and not (0 < (self.multi_label_threshold or 0) < 1):
            raise ModelConfigError("multi_label models need 0 < multi_label_threshold < 1")
        if self.task_type == ModelTaskType.DETECTION:
            raise ModelConfigError("detection models are not supported by this API version yet")


def load_model_config(model_dir: Path) -> ModelConfig:
    path = model_dir / CONFIG_FILENAME
    if not path.is_file():
        raise ModelConfigError(f"{CONFIG_FILENAME} not found in {model_dir.name}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    known = {"version", "class_labels", "task_type", "architecture", "input_size", "preprocessing",
             "multi_label_threshold", "model_file"}
    try:
        cfg = ModelConfig(**{k: v for k, v in raw.items() if k in known},
                          extra={k: v for k, v in raw.items() if k not in known})
        cfg = ModelConfig(**{**cfg.__dict__, "task_type": ModelTaskType(cfg.task_type)})
    except (TypeError, ValueError) as exc:
        raise ModelConfigError(f"invalid {CONFIG_FILENAME}: {exc}") from exc
    cfg.validate()
    return cfg


def default_class_labels() -> list[str]:
    return list(json.loads(DEFAULT_LABELS_FILE.read_text(encoding="utf-8"))["labels"])
