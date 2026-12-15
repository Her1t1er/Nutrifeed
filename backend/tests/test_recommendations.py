import pytest

from app.models.enums import NutritionCategoryCode
from app.services.classification_service import FoodFact, MealFacts, classify, meal_targets
from app.services.recommendation_service import recommend
from tests.conftest import API, foods_by_code, make_child, register, upload


def _analyse(client, headers, items, months_old=36, lang=None):
    child = make_child(client, headers, months_old=months_old)
    mid = upload(client, headers, child["id"]).json()["meal_id"]
    foods = foods_by_code(client, headers)
    client.post(f"{API}/meals/{mid}/confirm", headers=headers,
                json={"confirmed_foods": [{"food_id": foods[c]["id"]} for c, _ in items]})
    client.post(f"{API}/meals/{mid}/portions", headers=headers, json={"portions": [
        {"food_id": foods[c]["id"], "quantity": g, "unit": "g"} for c, g in items]})
    r = client.post(f"{API}/meals/{mid}/nutrition/calculate" + (f"?lang={lang}" if lang else ""), headers=headers)
    assert r.status_code == 200, r.text
    return mid, r.json()


def _fact(code, group):
    return FoodFact(code, {"en": code, "rw": code}, group)


# --- classification rules (pure) -----------------------------------------------------------

def test_balanced_rule():
    facts = MealFacts(36, [_fact("ubugari", "staple"), _fact("ibishyimbo", "protein"), _fact("isombe", "vegetables_fruit")],
                      {"energy_kcal": 445, "protein_g": 12.5, "iron_mg": 4.6, "vitamin_a_ug_rae": 140})
    result = classify(facts)
    assert result.category == NutritionCategoryCode.BALANCED
    assert result.facts["food_groups_present"] == ["staple", "protein", "vegetables_fruit"]


@pytest.mark.parametrize("groups,energy,expected", [
    (["staple", "protein"], 300, NutritionCategoryCode.NEEDS_IMPROVEMENT),       # 2 groups, enough energy
    (["staple", "protein", "vegetables_fruit"], 100, NutritionCategoryCode.LIMITED),  # all groups, tiny portion
    (["staple"], 400, NutritionCategoryCode.LIMITED),                           # one group
    (["staple", "protein", "vegetables_fruit"], 150, NutritionCategoryCode.NEEDS_IMPROVEMENT),  # ratio 0.45
])
def test_classification_rules(groups, energy, expected):
    # 36 months -> 1100 kcal/day x 0.3 = 330 kcal per meal
    assert meal_targets(36)["energy_kcal"] == pytest.approx(330)
    facts = MealFacts(36, [_fact(g, g) for g in groups], {"energy_kcal": energy})
    assert classify(facts).category == expected


def test_ai_confidence_is_not_an_input():
    """Classification is fully determined by foods, totals and age."""
    import inspect
    assert set(inspect.signature(MealFacts).parameters) == {"age_months", "foods", "totals", "portions_missing"}


def test_under_six_months_not_assessed():
    facts = MealFacts(4, [_fact("ubugari", "staple")], {"energy_kcal": 100})
    cls = classify(facts)
    assert cls.category == NutritionCategoryCode.NOT_APPLICABLE
    assert recommend(facts, cls) == [("talkToHealthWorker", "high")]


# --- full pipeline -----------------------------------------------------------------------

def test_balanced_meal_recommendations_english(client, parent):
    _, detail = _analyse(client, parent, [("ubugari", 150), ("ibishyimbo", 100), ("isombe", 50)])
    cls = detail["classification"]
    assert cls["category"] == "balanced" and cls["category_name"] == "Balanced meal"
    assert any("body-building" in s for s in cls["strengths"])
    assert any("not a medical assessment" in lim for lim in cls["limitations"])
    keys = [r["key"] for r in detail["recommendations"]["recommendations"]]
    assert keys == ["addFruit", "keepGoing"]
    assert "not a medical diagnosis" in detail["recommendations"]["disclaimer"]


def test_limited_meal_gets_practical_local_suggestions(client, parent):
    mid, detail = _analyse(client, parent, [("ubugari", 50)])
    assert detail["classification"]["category"] == "limited"
    recs = detail["recommendations"]["recommendations"]
    assert [r["key"] for r in recs] == ["addProtein", "addVegetables", "addIron", "addVitaminA", "portionSmall"]
    assert recs[0]["priority"] == "high" and "ibishyimbo" in recs[0]["body"]
    gaps = detail["classification"]["gaps"]
    assert any("No body-building food" in g for g in gaps) and any("Low in iron" in g for g in gaps)


def test_young_child_energy_advice(client, parent):
    _, detail = _analyse(client, parent, [("ubugari", 150), ("ibishyimbo", 100), ("dodo", 80)], months_old=18)
    assert "under2Energy" in [r["key"] for r in detail["recommendations"]["recommendations"]]


def test_kinyarwanda_responses(client):
    headers, _ = register(client, lang="rw")
    mid, detail = _analyse(client, headers, [("ubugari", 50)])
    assert detail["classification"]["category_name"] == "Ridafite intungamubiri zihagije"
    recs = client.get(f"{API}/meals/{mid}/recommendations", headers=headers).json()
    assert recs["language"] == "rw" and recs["recommendations"][0]["title"] == "Ongeramo ibyubaka umubiri"
    cls = client.get(f"{API}/meals/{mid}/classification", headers=headers).json()
    assert any("Nta byubaka umubiri" in g for g in cls["gaps"])
    # explicit language override
    en = client.get(f"{API}/meals/{mid}/recommendations?lang=en", headers=headers).json()
    assert en["recommendations"][0]["title"] == "Add a body-building food"
    assert "Ubugari" in client.get(f"{API}/meals/{mid}/classification", headers=headers).json()["strengths"][0]


def test_recommendations_require_analysis(client, parent):
    child = make_child(client, parent)
    mid = upload(client, parent, child["id"]).json()["meal_id"]
    assert client.get(f"{API}/meals/{mid}/recommendations", headers=parent).status_code == 409


def test_templates_cover_every_key():
    from app.content import templates
    t = templates()
    for key, entry in t["recommendations"].items():
        assert entry["en"]["title"] and entry["rw"]["title"], key
    for code in NutritionCategoryCode:
        assert code.value in t["categories"]
