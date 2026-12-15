import io
import json

import numpy as np
import pytest
from PIL import Image

from app.ai.model_config import ModelConfigError, default_class_labels, load_model_config
from app.ai.model_registry import registry
from app.ai.prediction import MockRecognizer, rank_predictions
from app.ai.preprocessing import preprocess_bytes
from app.models.enums import ModelTaskType, PredictionType
from tests.conftest import API, FixedRecognizer, image_bytes, make_child, upload, use_recognizer

PROBS = {"ubugari": 0.05, "isombe": 0.76, "ibishyimbo": 0.92, "ibijumba": 0.02, "dodo": 0.61}


def test_preprocessing_matches_mobilenet_v2():
    buf = io.BytesIO()
    Image.new("RGB", (500, 300), (255, 0, 127)).save(buf, format="PNG")
    x = preprocess_bytes(buf.getvalue(), 224)
    assert x.shape == (1, 224, 224, 3) and x.dtype == np.float32
    # mobilenet_v2.preprocess_input: x / 127.5 - 1
    assert np.allclose(x[0, 0, 0], [1.0, -1.0, 127 / 127.5 - 1])
    assert x.min() >= -1 and x.max() <= 1


def test_preprocessing_handles_greyscale_and_alpha():
    for mode in ("L", "RGBA"):
        buf = io.BytesIO()
        Image.new(mode, (64, 64)).save(buf, format="PNG")
        assert preprocess_bytes(buf.getvalue(), 96).shape == (1, 96, 96, 3)


def test_top_three_and_label_mapping(client, parent):
    use_recognizer(FixedRecognizer(PROBS))
    child = make_child(client, parent)
    body = upload(client, parent, child["id"]).json()
    assert body["recognition_status"] == "completed" and body["is_mock"] is False
    preds = body["predictions"]
    assert [p["food_code"] for p in preds] == ["ibishyimbo", "isombe", "dodo"]
    assert [p["rank"] for p in preds] == [1, 2, 3]
    assert [p["confidence"] for p in preds] == [0.92, 0.76, 0.61]  # straight from the model output
    foods = {f["code"]: f for f in client.get(f"{API}/foods", headers=parent).json()}
    assert preds[0]["food_id"] == foods["ibishyimbo"]["id"] and preds[0]["food_name"] == "Ibishyimbo"
    assert any("not a guarantee" in n for n in body["notices"])
    assert any("several foods" in n for n in body["notices"])  # single-label limitation is disclosed
    # predictions are stored and retrievable
    again = client.get(f"{API}/meals/{body['meal_id']}/predictions", headers=parent).json()
    assert again["predictions"] == preds


def test_labels_missing_from_catalogue_are_skipped(client, parent):
    use_recognizer(FixedRecognizer({"pizza": 0.99, **PROBS}))
    child = make_child(client, parent)
    preds = upload(client, parent, child["id"]).json()["predictions"]
    assert [p["food_code"] for p in preds] == ["ibishyimbo", "isombe", "dodo"]


def test_multi_label_model_returns_extra_foods_above_threshold(client, parent):
    probs = {"ubugari": 0.81, "isombe": 0.77, "ibishyimbo": 0.93, "ibijumba": 0.02, "dodo": 0.71}
    use_recognizer(FixedRecognizer(probs, task_type=ModelTaskType.MULTI_LABEL, threshold=0.5))
    child = make_child(client, parent)
    body = upload(client, parent, child["id"]).json()
    assert body["model_task_type"] == "multi_label"
    assert [p["food_code"] for p in body["predictions"]] == ["ibishyimbo", "ubugari", "isombe", "dodo"]
    assert all(p["above_threshold"] for p in body["predictions"])
    assert not any("several foods" in n for n in body["notices"])


def test_rank_predictions_unit():
    out = rank_predictions(np.array([0.1, 0.7, 0.2]), ["a", "b", "c"], 2, ModelTaskType.SINGLE_LABEL, None, "v", False)
    assert out.prediction_type == PredictionType.TOP_K
    assert [(s.label, s.rank) for s in out.scores] == [("b", 1), ("c", 2)]
    with pytest.raises(ValueError):
        rank_predictions(np.array([np.nan, 1]), ["a", "b"], 1, ModelTaskType.SINGLE_LABEL, None, "v", False)


def test_mock_recognizer_is_labelled(client, parent):
    child = make_child(client, parent)
    body = upload(client, parent, child["id"]).json()
    assert body["is_mock"] is True and body["model_version"] == "mock-development"
    assert body["notices"][0].startswith("DEVELOPMENT MOCK")
    assert len(body["predictions"]) == 3
    # deterministic: the same image gives the same mock output
    assert MockRecognizer(default_class_labels()).predict_probabilities(b"x").tolist() == \
        MockRecognizer(default_class_labels()).predict_probabilities(b"x").tolist()


def test_model_unavailable_falls_back_to_manual_selection(client, parent, monkeypatch):
    monkeypatch.setenv("AI_ALLOW_MOCK", "false")
    from app.core.config import get_settings
    get_settings.cache_clear()
    child = make_child(client, parent)
    r = upload(client, parent, child["id"])
    assert r.status_code == 201
    body = r.json()
    assert body["recognition_status"] == "unavailable" and body["predictions"] == []
    assert body["status"] == "awaiting_confirmation"
    assert "select the foods" in body["notices"][0]
    health = client.get(f"{API}/health").json()
    assert health["food_recognition"]["available"] is False


def test_recognition_failure_is_reported(client, parent):
    class Broken(FixedRecognizer):
        def predict_probabilities(self, image_bytes):
            raise RuntimeError("boom")

    use_recognizer(Broken(PROBS))
    child = make_child(client, parent)
    body = upload(client, parent, child["id"]).json()
    assert body["recognition_status"] == "failed" and body["status"] == "failed" and body["predictions"] == []
    assert "boom" not in json.dumps(body)


def test_model_is_loaded_once(client, parent, db):
    """The registry caches the loaded model; it is not reloaded per request."""
    from app.models.ai_model import ModelVersion
    from app.models.enums import ModelStatus
    rec = FixedRecognizer(PROBS)
    loads = []
    registry.loader = lambda version: loads.append(version.version) or rec
    db.add(ModelVersion(version="mnv2-1", task_type=ModelTaskType.SINGLE_LABEL, artifact_path="mnv2-1",
                        class_labels=list(PROBS), status=ModelStatus.ACTIVE, is_active=True))
    db.commit()
    child = make_child(client, parent)
    for _ in range(3):
        assert upload(client, parent, child["id"]).json()["model_version"] == "test-model-1"
    assert loads == ["mnv2-1"] and rec.calls == 3


def test_model_config_validation(tmp_path):
    (tmp_path / "model_config.json").write_text(json.dumps({
        "version": "v1", "class_labels": ["a", "a"], "task_type": "single_label"}))
    with pytest.raises(ModelConfigError):
        load_model_config(tmp_path)
    (tmp_path / "model_config.json").write_text(json.dumps({
        "version": "v1", "class_labels": ["a", "b"], "task_type": "multi_label"}))
    with pytest.raises(ModelConfigError, match="threshold"):
        load_model_config(tmp_path)
    (tmp_path / "model_config.json").write_text(json.dumps({
        "version": "v1", "class_labels": ["a", "b"], "preprocessing": "resnet"}))
    with pytest.raises(ModelConfigError, match="preprocessing"):
        load_model_config(tmp_path)
