import uuid

from tests.conftest import API, FixedRecognizer, foods_by_code, make_child, register, upload, use_recognizer

PROBS = {"ubugari": 0.05, "isombe": 0.76, "ibishyimbo": 0.92, "ibijumba": 0.02, "dodo": 0.61}


def _meal(client, headers):
    use_recognizer(FixedRecognizer(PROBS))
    child = make_child(client, headers)
    return upload(client, headers, child["id"]).json()["meal_id"]


def _confirm(client, headers, mid, *ids, method="post", **extra):
    url = f"{API}/meals/{mid}/confirm" if method == "post" else f"{API}/meals/{mid}/confirmed-foods"
    return getattr(client, method)(url, headers=headers,
                                   json={"confirmed_foods": [{"food_id": i} for i in ids], **extra})


def test_confirm_suggested_food(client, parent):
    mid = _meal(client, parent)
    foods = foods_by_code(client, parent)
    r = _confirm(client, parent, mid, foods["ibishyimbo"]["id"])
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "awaiting_portions" and body["confirmed"]
    cf = body["confirmed_foods"][0]
    assert cf["source"] == "ai_suggestion" and cf["matched_prediction_rank"] == 1


def test_select_food_outside_top_three(client, parent):
    mid = _meal(client, parent)
    foods = foods_by_code(client, parent)
    r = _confirm(client, parent, mid, foods["amata"]["id"])
    cf = r.json()["confirmed_foods"][0]
    assert cf["food_code"] == "amata" and cf["source"] == "catalogue" and cf["matched_prediction_rank"] is None


def test_confirm_multiple_foods_and_preserve_predictions(client, parent):
    mid = _meal(client, parent)
    foods = foods_by_code(client, parent)
    ids = [foods[c]["id"] for c in ("ubugari", "isombe", "ibishyimbo")]
    r = _confirm(client, parent, mid, *ids, meal_id=mid)
    assert {c["food_code"] for c in r.json()["confirmed_foods"]} == {"ubugari", "isombe", "ibishyimbo"}
    preds = client.get(f"{API}/meals/{mid}/predictions", headers=parent).json()["predictions"]
    assert [p["food_code"] for p in preds] == ["ibishyimbo", "isombe", "dodo"]  # original AI output unchanged


def test_duplicate_selections_are_merged(client, parent):
    mid = _meal(client, parent)
    fid = foods_by_code(client, parent)["dodo"]["id"]
    assert len(_confirm(client, parent, mid, fid, fid).json()["confirmed_foods"]) == 1


def test_reject_invalid_food_ids(client, parent):
    mid = _meal(client, parent)
    r = _confirm(client, parent, mid, str(uuid.uuid4()))
    assert r.status_code == 422 and r.json()["error"]["code"] == "FOOD_NOT_IN_CATALOGUE"
    assert client.post(f"{API}/meals/{mid}/confirm", headers=parent,
                       json={"confirmed_foods": []}).status_code == 422
    assert client.post(f"{API}/meals/{mid}/confirm", headers=parent,
                       json={"confirmed_foods": [{"food_id": "not-a-uuid"}]}).status_code == 422
    r = _confirm(client, parent, mid, foods_by_code(client, parent)["dodo"]["id"], meal_id=str(uuid.uuid4()))
    assert r.status_code == 422


def test_unsupported_food_reported(client, parent):
    mid = _meal(client, parent)
    r = _confirm(client, parent, mid, foods_by_code(client, parent)["ubugari"]["id"],
                 unsupported_foods=[{"name": "Inyama (meat)", "note": "small piece"}])
    assert r.json()["unsupported_foods"] == [{"name": "Inyama (meat)", "note": "small piece"}]


def test_confirm_twice_requires_put_and_put_corrects(client, parent):
    mid = _meal(client, parent)
    foods = foods_by_code(client, parent)
    _confirm(client, parent, mid, foods["isombe"]["id"])
    r = _confirm(client, parent, mid, foods["dodo"]["id"])
    assert r.status_code == 409 and r.json()["error"]["code"] == "ALREADY_CONFIRMED"
    r = _confirm(client, parent, mid, foods["dodo"]["id"], foods["ubugari"]["id"], method="put")
    assert r.status_code == 200
    assert {c["food_code"] for c in r.json()["confirmed_foods"]} == {"dodo", "ubugari"}  # isombe removed


def test_put_before_confirmation_rejected(client, parent):
    mid = _meal(client, parent)
    r = _confirm(client, parent, mid, foods_by_code(client, parent)["dodo"]["id"], method="put")
    assert r.status_code == 409


def test_nutrition_blocked_before_confirmation(client, parent):
    mid = _meal(client, parent)
    r = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent)
    assert r.status_code == 409 and r.json()["error"]["code"] == "FOODS_NOT_CONFIRMED"
    fid = foods_by_code(client, parent)["dodo"]["id"]
    r = client.post(f"{API}/meals/{mid}/portions", headers=parent,
                    json={"portions": [{"food_id": fid, "quantity": 50, "unit": "g"}]})
    assert r.status_code == 409


def test_manual_confirmation_when_recognition_unavailable(client, parent, monkeypatch):
    monkeypatch.setenv("AI_ALLOW_MOCK", "false")
    from app.core.config import get_settings
    get_settings.cache_clear()
    child = make_child(client, parent)
    mid = upload(client, parent, child["id"]).json()["meal_id"]
    r = _confirm(client, parent, mid, foods_by_code(client, parent)["isombe"]["id"])
    assert r.status_code == 200 and r.json()["confirmed_foods"][0]["source"] == "catalogue"


def test_view_only_user_cannot_confirm(client, parent):
    mid = _meal(client, parent)
    child_id = client.get(f"{API}/meals/{mid}", headers=parent).json()["child_id"]
    teacher, t = register(client, "teacher")
    client.post(f"{API}/children/{child_id}/access", json={"email": t["user"]["email"]}, headers=parent)
    assert client.get(f"{API}/meals/{mid}", headers=teacher).status_code == 200
    r = _confirm(client, teacher, mid, foods_by_code(client, parent)["dodo"]["id"])
    assert r.status_code == 403
