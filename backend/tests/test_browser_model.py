"""Food recognition models that run in the app (TensorFlow.js) and send their scores with the photo."""

import json

from app.core.config import get_settings
from tests.conftest import API, make_child, upload

LABELS = ["ubugari", "isombe", "ibishyimbo", "ibijumba", "dodo"]
VERSION = "web-test-1"


def _tfjs_dir(version=VERSION, labels=LABELS, outputs=None, write_shard=True, **config):
    d = get_settings().model_dir / version
    d.mkdir(parents=True)
    n = len(labels) if outputs is None else outputs
    (d / "model.json").write_text(json.dumps({
        "format": "graph-model",
        "signature": {"outputs": {"output_0": {"tensorShape": {"dim": [{"size": "-1"}, {"size": str(n)}]}}}},
        "modelTopology": {}, "weightsManifest": [{"paths": ["group1-shard1of1.bin"], "weights": []}]}))
    if write_shard:
        (d / "group1-shard1of1.bin").write_bytes(b"\0" * 16)
    (d / "model_config.json").write_text(json.dumps({
        "version": version, "runtime": "browser", "task_type": "single_label", "input_size": 224,
        "preprocessing": "raw_rgb_0_255", "class_labels": labels, **config}))
    return version


def _deploy(client, admin, version=VERSION):
    m = client.post(f"{API}/admin/models", headers=admin, json={"artifact_path": version})
    assert m.status_code == 201, m.text
    m = m.json()
    assert m["runtime"] == "browser"
    ev = client.post(f"{API}/admin/models/{m['id']}/evaluation", headers=admin, json={"top1_accuracy": 0.508})
    assert ev.json()["passed"] is True  # top-3 accuracy is not required by default
    r = client.post(f"{API}/admin/models/{m['id']}/deploy", headers=admin)
    assert r.status_code == 200, r.text
    return m


def _scores(version=VERSION, scores=(0.05, 0.6, 0.25, 0.04, 0.06)):
    return json.dumps({"model_version": version, "scores": list(scores)})


def test_register_checks_tfjs_files(client, admin_headers):
    r = client.post(f"{API}/admin/models", headers=admin_headers,
                    json={"artifact_path": _tfjs_dir("web-no-shard", write_shard=False)})
    assert r.status_code == 422 and "group1-shard1of1.bin" in r.json()["error"]["message"]
    r = client.post(f"{API}/admin/models", headers=admin_headers,
                    json={"artifact_path": _tfjs_dir("web-wrong-size", outputs=7)})
    assert r.status_code == 422 and "7 scores" in r.json()["error"]["message"]
    r = client.post(f"{API}/admin/models", headers=admin_headers,
                    json={"artifact_path": _tfjs_dir("web bad version")})
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_MODEL_CONFIG"


def test_model_info_for_the_app(client, admin_headers, parent):
    _tfjs_dir()
    _deploy(client, admin_headers)
    info = client.get(f"{API}/ai/model", headers=parent).json()
    assert info == {"available": True, "runtime": "browser", "model_version": VERSION, "is_mock": False,
                    "task_type": "single_label", "class_labels": LABELS, "input_size": 224,
                    "preprocessing": "raw_rgb_0_255", "multi_label_threshold": None,
                    "model_url": f"/models/{VERSION}/model.json"}
    assert client.get(f"{API}/ai/model").status_code == 401


def test_device_scores_become_suggestions(client, admin_headers, parent):
    _tfjs_dir()
    _deploy(client, admin_headers)
    child = make_child(client, parent)
    body = upload(client, parent, child["id"], client_predictions=_scores()).json()
    assert body["recognition_status"] == "completed" and body["is_mock"] is False
    assert body["model_version"] == VERSION
    assert [p["food_code"] for p in body["predictions"]] == ["isombe", "ibishyimbo", "dodo"]
    assert [p["confidence"] for p in body["predictions"]] == [0.6, 0.25, 0.06]


def test_missing_or_stale_device_scores_fall_back_to_manual_selection(client, admin_headers, parent):
    _tfjs_dir()
    _deploy(client, admin_headers)
    child = make_child(client, parent)
    cases = {
        None: "did not run on this device",
        _scores(version="web-old"): "older food recognition model",
        _scores(scores=(0.5, 0.5)): "could not be used",               # wrong number of scores
        _scores(scores=(0.9, 0.9, 0.9, 0.9, 0.9)): "could not be used",  # softmax scores must add up to 1
    }
    for scores, notice in cases.items():
        form = {"client_predictions": scores} if scores else {}
        r = upload(client, parent, child["id"], **form)
        assert r.status_code == 201, r.text
        body = r.json()
        assert body["recognition_status"] == "unavailable" and body["predictions"] == []
        assert any(notice in n for n in body["notices"]), (scores, body["notices"])
        assert body["status"] == "awaiting_confirmation"  # the user picks the foods from the list


def test_malformed_client_predictions_are_rejected(client, parent):
    child = make_child(client, parent)
    for bad in ("not json", json.dumps({"scores": [1.0]}), json.dumps({"model_version": "x", "scores": "a"})):
        r = upload(client, parent, child["id"], client_predictions=bad)
        assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_CLIENT_PREDICTIONS"
