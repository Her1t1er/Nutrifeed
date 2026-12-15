from tests.conftest import API, FixedRecognizer, foods_by_code, make_child, register, upload, use_recognizer

PROBS = {"ubugari": 0.9, "isombe": 0.05, "ibishyimbo": 0.03, "ibijumba": 0.01, "dodo": 0.01}


def _complete_meal(client, headers, child, items, date):
    mid = upload(client, headers, child["id"], meal_date=date).json()["meal_id"]
    foods = foods_by_code(client, headers)
    client.post(f"{API}/meals/{mid}/confirm", headers=headers,
                json={"confirmed_foods": [{"food_id": foods[c]["id"]} for c, _ in items]})
    client.post(f"{API}/meals/{mid}/portions", headers=headers, json={"portions": [
        {"food_id": foods[c]["id"], "quantity": g, "unit": "g"} for c, g in items]})
    client.post(f"{API}/meals/{mid}/nutrition/calculate", headers=headers)
    return mid


def test_child_report_and_trends(client, parent):
    use_recognizer(FixedRecognizer(PROBS))
    child = make_child(client, parent)
    _complete_meal(client, parent, child, [("ubugari", 150), ("ibishyimbo", 100), ("isombe", 50)],
                   "2026-11-02T12:00:00Z")
    _complete_meal(client, parent, child, [("ubugari", 50)], "2026-11-09T12:00:00Z")
    upload(client, parent, child["id"], meal_date="2026-11-04T08:00:00Z")  # not yet confirmed

    rep = client.get(f"{API}/reports/children/{child['id']}", headers=parent).json()
    assert rep["meals_recorded"] == 3 and rep["meals_with_nutrition"] == 2
    assert rep["category_distribution"] == {"balanced": 1, "limited": 1}
    assert rep["frequent_foods"][0]["code"] == "ubugari" and rep["frequent_foods"][0]["count"] == 2
    assert rep["average_per_meal_estimate"]["energy_kcal"] == (445 + 80) / 2
    assert "not the child's total daily intake" in rep["disclaimer"]["en"]

    trends = client.get(f"{API}/reports/children/{child['id']}/trends?period=day&date_from=2026-11-01"
                        f"&date_to=2026-11-30", headers=parent).json()
    assert [p["avg_energy_kcal_per_meal"] for p in trends["points"]] == [445, 80]
    weekly = client.get(f"{API}/reports/children/{child['id']}/trends?period=week&date_from=2026-11-01"
                        f"&date_to=2026-11-30", headers=parent).json()
    assert [p["meals_analysed"] for p in weekly["points"]] == [1, 1]  # Mon 2 Nov and Mon 9 Nov are different weeks

    summary = client.get(f"{API}/reports/summary", headers=parent).json()
    assert summary["scope"] == "user" and summary["children"] == 1 and summary["meals_awaiting_confirmation"] == 1


def test_reports_respect_access(client, parent):
    child = make_child(client, parent)
    other, _ = register(client)
    assert client.get(f"{API}/reports/children/{child['id']}", headers=other).status_code == 404


def test_admin_summary_is_aggregated(client, parent, admin_headers):
    use_recognizer(FixedRecognizer(PROBS))
    child = make_child(client, parent, name="Private Name")
    _complete_meal(client, parent, child, [("ubugari", 150)], "2026-11-02T12:00:00Z")          # top-1 accepted
    _complete_meal(client, parent, child, [("dodo", 80)], "2026-11-03T12:00:00Z")              # corrected
    s = client.get(f"{API}/reports/summary", headers=admin_headers).json()
    assert s["scope"] == "platform" and s["child_profiles"] == 1 and s["meal_analyses"] == 2
    assert s["users_by_role"]["parent"] == 1 and s["users_by_role"]["admin"] == 1
    corr = s["recognition_corrections"]
    assert corr["top1_confirmed"] == 1 and corr["no_suggestion_confirmed"] == 1
    assert corr["top1_acceptance_rate"] == 0.5 and corr["foods_added_from_catalogue"] == {"dodo": 1}
    assert "Private Name" not in str(s)  # no individual child data
