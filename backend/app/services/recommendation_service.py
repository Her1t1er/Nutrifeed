"""Practical, locally relevant dietary suggestions in English or Kinyarwanda.

Recommendation keys/priorities are stored per meal; the text is rendered from app/content/templates.json
at read time, so reviewed wording changes apply to past meals too. These are general suggestions, not
medical advice or treatment.
"""

from __future__ import annotations

from typing import Any

from app.content import nutrition_rules, templates
from app.models.enums import NutritionCategoryCode
from app.services.classification_service import ClassificationResult, MealFacts, meal_targets

DISCLAIMER = {
    "en": "These are general suggestions to improve meals. They are not a medical diagnosis or treatment. "
          "For concerns about a child's growth or health, talk to a health worker.",
    "rw": "Izi ni inama rusange zo kunoza amafunguro. Si isuzuma cyangwa ubuvuzi. Niba muhangayikishijwe "
          "n'imikurire cyangwa ubuzima bw'umwana, mubaze umujyanama w'ubuzima.",
}


def recommend(facts: MealFacts, classification: ClassificationResult,
              rules: dict[str, Any] | None = None) -> list[tuple[str, str]]:
    """Return [(key, priority)] in display order."""
    rules = rules or nutrition_rules()
    if classification.category == NutritionCategoryCode.NOT_APPLICABLE:
        return [("talkToHealthWorker", "high")]

    r = rules["recommendation_rules"]
    t = meal_targets(facts.age_months, rules)
    present = set(classification.facts.get("food_groups_present", []))
    groups = {f.diversity_group for f in facts.foods}
    totals = facts.totals
    recs: list[tuple[str, str]] = []

    if facts.portions_missing:
        recs.append(("addPortionInfo", "high"))
    if "protein" not in present:
        recs.append(("addProtein", "high"))
    if "vegetables_fruit" not in present:
        recs.append(("addVegetables", "high"))
    if totals.get("iron_mg") is not None and totals["iron_mg"] < t["iron_mg"] * rules["nutrient_gap_ratio"]:
        recs.append(("addIron", "medium"))
    if (totals.get("vitamin_a_ug_rae") is not None
            and totals["vitamin_a_ug_rae"] < t["vitamin_a_ug_rae"] * rules["nutrient_gap_ratio"]):
        recs.append(("addVitaminA", "medium"))
    energy = totals.get("energy_kcal") or 0.0
    if not facts.portions_missing:  # energy is underestimated when portions are missing
        if energy < t["energy_kcal"] * r["portion_small_energy_ratio"]:
            recs.append(("portionSmall", "medium"))
        elif energy > t["energy_kcal"] * r["portion_large_energy_ratio"]:
            recs.append(("portionLarge", "low"))
    if (facts.age_months < r["young_child_age_months"] and totals.get("fat_g") is not None
            and totals["fat_g"] < r["young_child_min_fat_g"]):
        recs.append(("under2Energy", "medium"))
    if not recs:
        if "fruit" not in groups:
            recs.append(("addFruit", "low"))
        recs.append(("keepGoing", "low"))
    return recs


def render(key: str, lang: str) -> dict[str, str]:
    entry = templates()["recommendations"][key]
    text = entry.get(lang) or entry["en"]
    return {"title": text["title"], "body": text["body"]}


def templates_version() -> str:
    return templates()["version"]
