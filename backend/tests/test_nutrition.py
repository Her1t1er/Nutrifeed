from tests.conftest import API, foods_by_code, make_child, upload


def _confirmed_meal(client, headers, codes, months_old=36):
    child = make_child(client, headers, months_old=months_old)
    mid = upload(client, headers, child["id"]).json()["meal_id"]
    foods = foods_by_code(client, headers)
    r = client.post(f"{API}/meals/{mid}/confirm", headers=headers,
                    json={"confirmed_foods": [{"food_id": foods[c]["id"]} for c in codes]})
    assert r.status_code == 200, r.text
    return mid, foods


def _portions(client, headers, mid, foods, items):
    return client.post(f"{API}/meals/{mid}/portions", headers=headers, json={"portions": [
        {"food_id": foods[code]["id"], "quantity": q, "unit": unit} for code, q, unit in items]})


def test_portion_based_calculation_single_food(client, parent):
    mid, foods = _confirmed_meal(client, parent, ["ubugari"])
    assert _portions(client, parent, mid, foods, [("ubugari", 150, "g")]).status_code == 200
    r = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent)
    assert r.status_code == 200, r.text
    n = r.json()["nutrition"]
    # 150 g / 100 g x 160 kcal = 240 kcal ; x 1.0 g protein = 1.5 g
    assert n["totals"]["energy_kcal"] == 240 and n["totals"]["protein_g"] == 1.5
    assert n["is_estimate"] is True and n["is_complete"] is True
    assert n["per_food"][0]["quantity_grams"] == 150 and n["per_food"][0]["status"] == "calculated"
    assert n["units"]["vitamin_a_ug_rae"] == "µg RAE"


def test_multiple_food_meal_and_units(client, parent):
    mid, foods = _confirmed_meal(client, parent, ["ubugari", "ibishyimbo", "isombe"])
    r = _portions(client, parent, mid, foods, [("ubugari", 150, "g"), ("ibishyimbo", 1, "serving"),
                                               ("isombe", 50, "g")])
    assert r.status_code == 200
    detail = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent).json()
    totals = detail["nutrition"]["totals"]
    assert totals["energy_kcal"] == 240 + 130 + 75
    assert totals["protein_g"] == 12.5
    assert detail["status"] == "completed"
    per_food = {p["food_code"]: p for p in detail["nutrition"]["per_food"]}
    assert per_food["ibishyimbo"]["quantity"] == 1 and per_food["ibishyimbo"]["quantity_grams"] == 100
    assert per_food["isombe"]["nutrients"]["energy_kcal"] == 75
    # stored and retrievable
    again = client.get(f"{API}/meals/{mid}/nutrition", headers=parent).json()
    assert again["totals"] == totals
    # the history list carries what the frontend needs to draw summaries without N detail requests
    item = client.get(f"{API}/meals", headers=parent).json()["items"][0]
    assert item["totals"] == totals and item["category"] == detail["classification"]["category"]
    assert {f["food_code"]: f["quantity_grams"] for f in item["foods"]} == {"ubugari": 150, "ibishyimbo": 100,
                                                                             "isombe": 50}
    assert item["child_age_months"] == detail["child_age_months"]
    assert item["image_url"].startswith(f"{API}/meals/{mid}/image?token=")


def test_millilitres_need_a_density(client, parent):
    mid, foods = _confirmed_meal(client, parent, ["amata", "ubugari"])
    assert _portions(client, parent, mid, foods, [("amata", 200, "ml")]).status_code == 200
    r = _portions(client, parent, mid, foods, [("ubugari", 200, "ml")])
    assert r.status_code == 422 and r.json()["error"]["code"] == "UNIT_NOT_SUPPORTED"
    _portions(client, parent, mid, foods, [("ubugari", 100, "g")])
    detail = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent).json()
    milk = next(p for p in detail["nutrition"]["per_food"] if p["food_code"] == "amata")
    assert milk["quantity_grams"] == 206.0 and milk["nutrients"]["energy_kcal"] == 132  # 206 g x 0.64


def test_household_measure_requires_definition(client, parent):
    mid, foods = _confirmed_meal(client, parent, ["ubugari"])
    r = client.post(f"{API}/meals/{mid}/portions", headers=parent, json={"portions": [
        {"food_id": foods["ubugari"]["id"], "quantity": 1, "unit": "household"}]})
    assert r.status_code == 422


def test_missing_portion_information(client, parent):
    mid, foods = _confirmed_meal(client, parent, ["ubugari", "isombe"])
    r = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent)
    assert r.status_code == 422 and r.json()["error"]["code"] == "PORTIONS_REQUIRED"

    _portions(client, parent, mid, foods, [("ubugari", 150, "g")])
    detail = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent).json()
    n = detail["nutrition"]
    assert n["is_complete"] is False and detail["status"] == "awaiting_portions"
    assert n["totals"]["energy_kcal"] == 240  # isombe is NOT guessed
    assert any("Portion sizes are missing for: Cassava leaves" in lim for lim in n["limitations"])
    assert detail["recommendations"]["recommendations"][0]["key"] == "addPortionInfo"


def test_portion_update_invalidates_results(client, parent):
    mid, foods = _confirmed_meal(client, parent, ["ubugari"])
    portion = _portions(client, parent, mid, foods, [("ubugari", 150, "g")]).json()[0]["portion"]
    client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent)
    r = client.put(f"{API}/meals/{mid}/portions/{portion['id']}", headers=parent,
                   json={"quantity": 300, "unit": "g"})
    assert r.status_code == 200 and r.json()["portion"]["quantity_grams"] == 300
    assert client.get(f"{API}/meals/{mid}/nutrition", headers=parent).status_code == 409  # must recalculate
    detail = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent).json()
    assert detail["nutrition"]["totals"]["energy_kcal"] == 480


def test_portion_for_unconfirmed_food_rejected(client, parent):
    mid, foods = _confirmed_meal(client, parent, ["ubugari"])
    r = _portions(client, parent, mid, foods, [("dodo", 50, "g")])
    assert r.status_code == 422 and r.json()["error"]["code"] == "FOOD_NOT_CONFIRMED"


def test_implausible_portion_rejected(client, parent):
    mid, foods = _confirmed_meal(client, parent, ["ubugari"])
    assert _portions(client, parent, mid, foods, [("ubugari", 4000, "g")]).status_code == 422


def test_missing_nutritional_reference_data(client, parent, admin_headers):
    new_food = client.post(f"{API}/admin/foods", headers=admin_headers, json={
        "code": "inyama", "name_en": "Meat", "name_rw": "Inyama", "category_code": "protein"}).json()
    mid, foods = _confirmed_meal(client, parent, ["inyama"])
    _portions(client, parent, mid, foods, [("inyama", 50, "g")])
    r = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent)
    assert r.status_code == 422 and r.json()["error"]["code"] == "NUTRITION_DATA_MISSING"

    r = client.put(f"{API}/meals/{mid}/confirmed-foods", headers=parent, json={"confirmed_foods": [
        {"food_id": new_food["id"]}, {"food_id": foods["ubugari"]["id"]}]})
    _portions(client, parent, mid, foods, [("ubugari", 100, "g")])
    n = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent).json()["nutrition"]
    assert n["is_complete"] is False and n["totals"]["energy_kcal"] == 160
    statuses = {p["food_code"]: p["status"] for p in n["per_food"]}
    assert statuses == {"inyama": "missing_composition", "ubugari": "calculated"}
    assert any("Nutrition data is not yet available for: Meat" in lim for lim in n["limitations"])


def test_unverified_data_and_unsupported_foods_are_disclosed(client, parent):
    child = make_child(client, parent)
    mid = upload(client, parent, child["id"]).json()["meal_id"]
    foods = foods_by_code(client, parent)
    client.post(f"{API}/meals/{mid}/confirm", headers=parent, json={
        "confirmed_foods": [{"food_id": foods["ubugari"]["id"]}], "unsupported_foods": [{"name": "Chapati"}]})
    _portions(client, parent, mid, foods, [("ubugari", 100, "g")])
    n = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent).json()["nutrition"]
    assert n["is_complete"] is False
    text = " ".join(n["limitations"])
    assert "Chapati" in text and "not yet verified" in text and "estimates" in text


def test_ai_predictions_never_used_for_nutrition(client, parent):
    """The AI suggested foods are ignored; only the confirmed food is counted."""
    from tests.conftest import FixedRecognizer, use_recognizer
    use_recognizer(FixedRecognizer({"ubugari": 0.9, "isombe": 0.05, "ibishyimbo": 0.03, "ibijumba": 0.01,
                                    "dodo": 0.01}))
    mid, foods = _confirmed_meal(client, parent, ["dodo"])
    _portions(client, parent, mid, foods, [("dodo", 80, "g")])
    n = client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=parent).json()["nutrition"]
    assert [p["food_code"] for p in n["per_food"]] == ["dodo"] and n["totals"]["energy_kcal"] == 20
