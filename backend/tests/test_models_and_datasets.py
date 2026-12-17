import io
import json

from PIL import Image

from app.ai.model_loader import ModelLoadError
from app.ai.model_registry import registry
from app.core.config import get_settings
from app.services.dataset_service import group_near_duplicates, split_for_group
from tests.conftest import API, FixedRecognizer, foods_by_code, image_bytes, make_child, upload

LABELS = ["ubugari", "isombe", "ibishyimbo", "ibijumba", "dodo"]


def _model_dir(version, labels=LABELS):
    d = get_settings().model_dir / version
    d.mkdir(parents=True)
    (d / "model.keras").write_bytes(b"fake keras archive for tests")
    (d / "model_config.json").write_text(json.dumps({
        "version": version, "architecture": "mobilenet_v2", "task_type": "single_label", "input_size": 224,
        "preprocessing": "mobilenet_v2", "class_labels": labels}))
    return version


def _register(client, admin, version, labels=LABELS):
    return client.post(f"{API}/admin/models", headers=admin, json={"artifact_path": _model_dir(version, labels)})


def _evaluate(client, admin, model_id, top1, top3=0.99):
    return client.post(f"{API}/admin/models/{model_id}/evaluation", headers=admin,
                       json={"top1_accuracy": top1, "top3_accuracy": top3, "macro_f1": top1 - 0.02})


def _fake_loader(probs_by_version):
    return lambda v: FixedRecognizer(dict(zip(v.class_labels, probs_by_version[v.version])), version=v.version)


def test_register_validates_catalogue_compatibility(client, admin_headers):
    r = _register(client, admin_headers, "bad-labels", labels=["ubugari", "pizza"])
    assert r.status_code == 422 and r.json()["error"]["details"]["missing_labels"] == ["pizza"]
    r = client.post(f"{API}/admin/models", headers=admin_headers, json={"artifact_path": "../../etc"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_MODEL_PATH"
    r = _register(client, admin_headers, "mnv2-1")
    assert r.status_code == 201 and r.json()["status"] == "registered" and r.json()["class_labels"] == LABELS


def test_evaluation_gates_deployment(client, admin_headers):
    m = _register(client, admin_headers, "mnv2-1").json()
    ev = _evaluate(client, admin_headers, m["id"], 0.4).json()
    assert ev["passed"] is False and "top1_accuracy below 0.5" in ev["failure_reasons"]
    r = client.post(f"{API}/admin/models/{m['id']}/deploy", headers=admin_headers)
    assert r.status_code == 409 and r.json()["error"]["code"] == "MODEL_NOT_APPROVED"
    assert _evaluate(client, admin_headers, m["id"], 0.9).json()["passed"] is True
    hist = client.get(f"{API}/admin/models/{m['id']}/evaluation", headers=admin_headers).json()
    assert [e["passed"] for e in hist] == [False, True]


def test_deploy_serves_predictions_and_rollback(client, admin_headers, parent):
    registry.loader = _fake_loader({"mnv2-1": [0.1, 0.1, 0.6, 0.1, 0.1], "mnv2-2": [0.7, 0.1, 0.1, 0.05, 0.05]})
    m1 = _register(client, admin_headers, "mnv2-1").json()
    _evaluate(client, admin_headers, m1["id"], 0.85)
    assert client.post(f"{API}/admin/models/{m1['id']}/deploy", headers=admin_headers).json()["is_active"]

    child = make_child(client, parent)
    body = upload(client, parent, child["id"]).json()
    assert body["model_version"] == "mnv2-1" and body["is_mock"] is False
    assert body["predictions"][0]["food_code"] == "ibishyimbo"

    m2 = _register(client, admin_headers, "mnv2-2").json()
    worse = _evaluate(client, admin_headers, m2["id"], 0.82).json()  # passes thresholds but regresses vs active
    assert worse["passed"] is False and any("worse than the active" in r for r in worse["failure_reasons"])
    _evaluate(client, admin_headers, m2["id"], 0.88)
    client.post(f"{API}/admin/models/{m2['id']}/deploy", headers=admin_headers)
    assert upload(client, parent, child["id"]).json()["model_version"] == "mnv2-2"

    models = {m["version"]: m for m in client.get(f"{API}/admin/models", headers=admin_headers).json()}
    assert models["mnv2-1"]["status"] == "retired" and models["mnv2-2"]["status"] == "active"

    r = client.post(f"{API}/admin/models/{m1['id']}/rollback", headers=admin_headers)
    assert r.status_code == 200 and r.json()["is_active"]
    assert upload(client, parent, child["id"]).json()["model_version"] == "mnv2-1"
    active = client.get(f"{API}/admin/models/active", headers=admin_headers).json()
    assert active["model_version"] == "mnv2-1" and active["is_mock"] is False
    # cannot roll back to a model that was never deployed
    m3 = _register(client, admin_headers, "mnv2-3").json()
    assert client.post(f"{API}/admin/models/{m3['id']}/rollback", headers=admin_headers).status_code == 409
    actions = [log["action"] for log in client.get(f"{API}/admin/audit-logs", headers=admin_headers).json()["items"]]
    assert "model.rollback" in actions and "model.deploy" in actions


def test_unloadable_model_is_not_deployed(client, admin_headers):
    def broken(_):
        raise ModelLoadError("TensorFlow is not installed")
    registry.loader = broken
    m = _register(client, admin_headers, "mnv2-1").json()
    _evaluate(client, admin_headers, m["id"], 0.9)
    r = client.post(f"{API}/admin/models/{m['id']}/deploy", headers=admin_headers)
    assert r.status_code == 503 and r.json()["error"]["code"] == "MODEL_LOAD_FAILED"
    assert client.get(f"{API}/admin/models/active", headers=admin_headers).json()["model"] is None


def test_active_model_failing_at_runtime_reports_unavailable(client, admin_headers, parent, monkeypatch):
    registry.loader = _fake_loader({"mnv2-1": [0.2] * 5})
    m = _register(client, admin_headers, "mnv2-1").json()
    _evaluate(client, admin_headers, m["id"], 0.9)
    client.post(f"{API}/admin/models/{m['id']}/deploy", headers=admin_headers)
    registry.reset()  # e.g. a new worker process

    def broken(_):
        raise ModelLoadError("file missing")
    registry.loader = broken
    child = make_child(client, parent)
    body = upload(client, parent, child["id"]).json()
    assert body["recognition_status"] == "unavailable" and body["is_mock"] is False  # no silent mock fallback


# --- dataset preparation -------------------------------------------------------------------

def test_near_duplicate_grouping_and_stable_splits():
    class Ex:
        def __init__(self, i, sha, ph):
            self.id, self.sha256, self.perceptual_hash = i, sha, ph
    exs = [Ex(1, "a" * 64, "ffff0000ffff0000"), Ex(2, "b" * 64, "ffff0000ffff0001"),  # 1 bit apart
           Ex(3, "c" * 64, "0000ffff0000ffff")]
    groups = group_near_duplicates(exs, 6)
    assert groups[1] == groups[2] != groups[3]
    assert split_for_group(groups[1]) == split_for_group(groups[1])


def test_prepare_dataset_without_leakage(client, parent, admin_headers):
    child = make_child(client, parent)
    foods = foods_by_code(client, parent)
    base = image_bytes(seed=11, size=(400, 300))
    # near-duplicate: same photo slightly re-compressed
    img = Image.open(io.BytesIO(base))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=70)
    photos = [base, buf.getvalue()] + [image_bytes(seed=s, size=(400, 300)) for s in range(20, 30)]
    for i, data in enumerate(photos):
        mid = upload(client, parent, child["id"], data=data).json()["meal_id"]
        code = "ubugari" if i < 2 else ["isombe", "dodo", "ibishyimbo"][i % 3]
        client.post(f"{API}/meals/{mid}/confirm", headers=parent,
                    json={"confirmed_foods": [{"food_id": foods[code]["id"]}]})
        client.post(f"{API}/meals/{mid}/consent", headers=parent, json={"granted": True, "guardian_attestation": True})

    r = client.post(f"{API}/admin/dataset/prepare", headers=admin_headers, json={"version": "ds-test"})
    assert r.status_code == 202
    dv = r.json()
    assert dv["status"] == "ready" and dv["counts"]["total"] == 12, dv
    assert sum(dv["counts"]["by_split"].values()) == 12
    assert dv["counts"]["duplicate_groups"] == 11  # the two near-duplicates share one group

    root = get_settings().storage_dir / "datasets" / "ds-test"
    rows = (root / "manifest.csv").read_text().splitlines()[1:]
    split_by_group = {}
    for row in rows:
        _, split, _, _, _, group = row.split(",")
        assert split_by_group.setdefault(group, split) == split  # a group never spans two splits
    assert json.loads((root / "labels.json").read_text())["labels"] == ["dodo", "ibishyimbo", "isombe", "ubugari"]

    # training job coordination (training itself runs externally)
    job = client.post(f"{API}/admin/training-jobs", headers=admin_headers,
                      json={"dataset_version_id": dv["id"]}).json()
    assert job["status"] == "awaiting_external_training"
    spec = json.loads((get_settings().storage_dir / job["job_spec_key"]).read_text())
    assert spec["examples"] == 12 and spec["preprocessing"] == "mobilenet_v2"

    dup = client.post(f"{API}/admin/dataset/prepare", headers=admin_headers, json={"version": "ds-test"})
    assert dup.status_code == 409


def test_prepare_with_unknown_label_set_rejected(client, admin_headers):
    r = client.post(f"{API}/admin/dataset/prepare", headers=admin_headers, json={"label_set": ["pizza"]})
    assert r.status_code == 422
