from sqlalchemy import select

from app.core.config import get_settings
from app.models.consent import ConsentWithdrawal, TrainingExample
from app.models.enums import TrainingExampleStatus
from tests.conftest import API, foods_by_code, image_bytes, make_child, register, upload


def _confirmed(client, headers, child=None, codes=("ubugari", "isombe"), data=None, **confirm_extra):
    child = child or make_child(client, headers)
    mid = upload(client, headers, child["id"], data=data).json()["meal_id"]
    foods = foods_by_code(client, headers)
    r = client.post(f"{API}/meals/{mid}/confirm", headers=headers, json={
        "confirmed_foods": [{"food_id": foods[c]["id"]} for c in codes], **confirm_extra})
    assert r.status_code == 200
    return mid


def _grant(client, headers, mid):
    return client.post(f"{API}/meals/{mid}/consent", headers=headers,
                       json={"granted": True, "guardian_attestation": True})


def _training_files():
    return list((get_settings().storage_dir / "training-consented").glob("*.jpg"))


def test_consent_text_available(client, parent):
    t = client.get(f"{API}/consent/text", headers=parent).json()
    assert t["version"] and "withdraw" in t["en"] and t["rw"]


def test_not_asked_by_default(client, parent):
    mid = _confirmed(client, parent)
    assert client.get(f"{API}/meals/{mid}/consent", headers=parent).json()["status"] == "not_asked"
    assert not _training_files()


def test_consent_granted(client, parent, db):
    mid = _confirmed(client, parent)
    r = _grant(client, parent, mid)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "granted" and body["granted_at"] and body["training_example_status"] == "pending_review"
    assert len(_training_files()) == 1
    ex = db.scalar(select(TrainingExample))
    assert ex.labels == ["isombe", "ubugari"] and ex.status == TrainingExampleStatus.PENDING_REVIEW
    assert client.get(f"{API}/meals/{mid}", headers=parent).json()["consent"]["status"] == "granted"
    assert _grant(client, parent, mid).status_code == 409


def test_consent_requires_attestation_and_confirmation(client, parent):
    child = make_child(client, parent)
    mid = upload(client, parent, child["id"]).json()["meal_id"]
    r = _grant(client, parent, mid)
    assert r.status_code == 409 and r.json()["error"]["code"] == "FOODS_NOT_CONFIRMED"
    mid = _confirmed(client, parent)
    r = client.post(f"{API}/meals/{mid}/consent", headers=parent, json={"granted": True})
    assert r.status_code == 422 and r.json()["error"]["code"] == "GUARDIAN_ATTESTATION_REQUIRED"


def test_only_the_childs_guardian_can_consent(client, parent):
    child = make_child(client, parent)
    chw, c = register(client, "chw")
    client.post(f"{API}/children/{child['id']}/access", json={"email": c["user"]["email"], "access_level": "manage"},
                headers=parent)
    mid = _confirmed(client, chw, child=child)
    r = _grant(client, chw, mid)
    assert r.status_code == 403 and r.json()["error"]["code"] == "CONSENT_NOT_ALLOWED"


def test_consent_declined(client, parent, db):
    mid = _confirmed(client, parent)
    foods = foods_by_code(client, parent)
    client.post(f"{API}/meals/{mid}/portions", headers=parent, json={"portions": [
        {"food_id": foods["ubugari"]["id"], "quantity": 100, "unit": "g"},
        {"food_id": foods["isombe"]["id"], "quantity": 50, "unit": "g"}]})
    r = client.post(f"{API}/meals/{mid}/consent", headers=parent, json={"granted": False})
    assert r.json()["status"] == "declined"
    assert not _training_files() and db.scalar(select(TrainingExample)) is None
    # the meal analysis continues normally
    assert client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent).json()["status"] == "completed"
    # the user may change their mind later
    assert _grant(client, parent, mid).json()["status"] == "granted"


def test_consent_withdrawal(client, parent, db, admin_headers):
    mid = _confirmed(client, parent)
    _grant(client, parent, mid)
    client.post(f"{API}/admin/dataset/prepare", headers=admin_headers, json={"version": "ds-1"})
    dataset_dir = get_settings().storage_dir / "datasets" / "ds-1"
    assert len(list(dataset_dir.rglob("*.jpg"))) == 1

    r = client.delete(f"{API}/meals/{mid}/consent", headers=parent)
    assert r.status_code == 200 and r.json()["status"] == "withdrawn"
    assert r.json()["training_example_status"] == "withdrawn"
    assert not _training_files() and not list(dataset_dir.rglob("*.jpg"))  # every copy deleted
    ex = db.scalar(select(TrainingExample))
    assert ex.storage_key is None and ex.deleted_at is not None
    w = db.scalar(select(ConsentWithdrawal))
    assert w.affected_dataset_versions == ["ds-1"] and w.training_copy_deleted_at is not None
    # excluded from future datasets
    v2 = client.post(f"{API}/admin/dataset/prepare", headers=admin_headers, json={"version": "ds-2"}).json()
    assert v2["counts"]["total"] == 0
    assert client.delete(f"{API}/meals/{mid}/consent", headers=parent).status_code == 404


def test_withdrawal_after_training_flags_models(client, parent, db, admin_headers):
    from app.models.ai_model import DatasetVersion, ModelVersion
    from app.models.enums import ModelStatus, ModelTaskType
    mid = _confirmed(client, parent)
    _grant(client, parent, mid)
    client.post(f"{API}/admin/dataset/prepare", headers=admin_headers, json={"version": "ds-1"})
    dv = db.scalar(select(DatasetVersion))
    db.add(ModelVersion(version="mnv2-trained-on-ds1", task_type=ModelTaskType.SINGLE_LABEL, artifact_path="x",
                        class_labels=["ubugari"], status=ModelStatus.RETIRED, dataset_version_id=dv.id))
    db.commit()
    client.delete(f"{API}/meals/{mid}/consent", headers=parent)
    db.expire_all()
    w = db.scalar(select(ConsentWithdrawal))
    assert w.retraining_review_required is True
    assert w.affected_model_versions[0]["version"] == "mnv2-trained-on-ds1"


def test_deleting_meal_withdraws_consent(client, parent, db):
    mid = _confirmed(client, parent)
    _grant(client, parent, mid)
    client.delete(f"{API}/meals/{mid}", headers=parent)
    assert not _training_files()
    assert db.scalar(select(TrainingExample)).status == TrainingExampleStatus.WITHDRAWN


def test_label_correction_updates_training_labels(client, parent, db):
    mid = _confirmed(client, parent)
    _grant(client, parent, mid)
    foods = foods_by_code(client, parent)
    client.put(f"{API}/meals/{mid}/confirmed-foods", headers=parent,
               json={"confirmed_foods": [{"food_id": foods["dodo"]["id"]}]})
    assert db.scalar(select(TrainingExample)).labels == ["dodo"]


def test_regrant_after_withdrawal_creates_new_example(client, parent, db):
    mid = _confirmed(client, parent)
    _grant(client, parent, mid)
    client.delete(f"{API}/meals/{mid}/consent", headers=parent)
    assert _grant(client, parent, mid).json()["training_example_status"] == "pending_review"
    statuses = sorted(e.status.value for e in db.scalars(select(TrainingExample)).all())
    assert statuses == ["pending_review", "withdrawn"] and len(_training_files()) == 1


# --- dataset eligibility -------------------------------------------------------------------

def _review(client, admin_headers):
    return client.post(f"{API}/admin/dataset/review", headers=admin_headers).json()


def _statuses(db):
    db.expire_all()
    return {tuple(e.labels): (e.status.value, e.review_reasons) for e in db.scalars(select(TrainingExample)).all()}


def test_dataset_eligibility(client, parent, admin_headers, db):
    from PIL import Image
    import io
    good = _confirmed(client, parent, codes=("ubugari",), data=image_bytes(seed=1))
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), (5, 5, 5)).save(buf, format="JPEG")
    dark = _confirmed(client, parent, codes=("dodo",), data=buf.getvalue())
    incomplete = _confirmed(client, parent, codes=("isombe",), data=image_bytes(seed=2),
                            unsupported_foods=[{"name": "Chapati"}])
    for mid in (good, dark, incomplete):
        _grant(client, parent, mid)
    declined = _confirmed(client, parent, codes=("ibijumba",), data=image_bytes(seed=3))
    client.post(f"{API}/meals/{declined}/consent", headers=parent, json={"granted": False})

    result = _review(client, admin_headers)
    assert result == {"eligible": 1, "rejected": 2}
    st = _statuses(db)
    assert st[("ubugari",)][0] == "eligible"
    assert st[("dodo",)] == ("rejected", ["too_dark_or_too_bright", "too_blurry"])
    assert st[("isombe",)] == ("rejected", ["incomplete_labels"])
    assert ("ibijumba",) not in st  # declined photos never enter the dataset workflow

    summary = client.get(f"{API}/admin/dataset/summary", headers=admin_headers).json()
    assert summary["consents"] == {"granted": 3, "declined": 1, "withdrawn": 0}
    assert summary["eligible_label_distribution"] == {"ubugari": 1}
    page = client.get(f"{API}/admin/dataset/examples?status=rejected", headers=admin_headers).json()
    assert page["total"] == 2


def test_duplicates_and_conflicting_labels(client, parent, admin_headers, db):
    same = image_bytes(seed=7)
    a = _confirmed(client, parent, codes=("ubugari",), data=same)
    b = _confirmed(client, parent, codes=("ubugari",), data=same)
    other = image_bytes(seed=8)
    c = _confirmed(client, parent, codes=("dodo",), data=other)
    d = _confirmed(client, parent, codes=("isombe",), data=other)
    for mid in (a, b, c, d):
        _grant(client, parent, mid)
    _review(client, admin_headers)
    db.expire_all()
    reasons = sorted(tuple(e.review_reasons) for e in db.scalars(select(TrainingExample)).all())
    assert reasons == [(), ("conflicting_labels",), ("conflicting_labels",), ("exact_duplicate",)]


def test_admin_example_image_is_audited(client, parent, admin_headers):
    mid = _confirmed(client, parent)
    _grant(client, parent, mid)
    ex = client.get(f"{API}/admin/dataset/examples", headers=admin_headers).json()["items"][0]
    assert client.get(f"{API}/admin/dataset/examples/{ex['id']}/image", headers=admin_headers).status_code == 200
    logs = client.get(f"{API}/admin/audit-logs?action=dataset.example_image_view", headers=admin_headers).json()
    assert logs["total"] == 1
    assert client.get(f"{API}/admin/dataset/examples/{ex['id']}/image", headers=parent).status_code == 403
