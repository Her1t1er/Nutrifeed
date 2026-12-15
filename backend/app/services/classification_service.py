"""Rule-based meal classification (Balanced / Needs improvement / Nutritionally limited).

Rules live in app/content/nutrition_rules.json and consider food-group diversity, estimated energy
relative to an age-appropriate per-meal share, and selected nutrients. AI confidence is never used.
A single meal's category says nothing definitive about a child's overall nutritional status.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.content import nutrition_rules
from app.models.enums import NutritionCategoryCode


@dataclass
class FoodFact:
    code: str
    names: dict[str, str]
    diversity_group: str


@dataclass
class MealFacts:
    age_months: int
    foods: list[FoodFact]
    totals: dict[str, float | None]
    portions_missing: bool = False


@dataclass
class ClassificationResult:
    category: NutritionCategoryCode
    strengths: list[dict[str, Any]] = field(default_factory=list)
    gaps: list[dict[str, Any]] = field(default_factory=list)
    limitations: list[dict[str, Any]] = field(default_factory=list)
    facts: dict[str, Any] = field(default_factory=dict)


def age_band(age_months: int, rules: dict[str, Any] | None = None) -> dict[str, Any]:
    rules = rules or nutrition_rules()
    for band in rules["age_bands"]:
        if age_months < band["max_age_months"]:
            return band
    return rules["age_bands"][-1]


def meal_targets(age_months: int, rules: dict[str, Any] | None = None) -> dict[str, float]:
    rules = rules or nutrition_rules()
    share = rules["meal_share_of_daily_needs"]
    return {k: v * share for k, v in age_band(age_months, rules)["daily"].items()}


def classify(facts: MealFacts, rules: dict[str, Any] | None = None) -> ClassificationResult:
    rules = rules or nutrition_rules()
    common = [{"key": "not_diagnosis"}]
    if rules["review_status"].upper().startswith("DRAFT"):
        common.append({"key": "rules_draft"})

    if facts.age_months < rules["min_age_months_for_meal_assessment"]:
        return ClassificationResult(NutritionCategoryCode.NOT_APPLICABLE,
                                    limitations=[{"key": "under_6_months"}, *common],
                                    facts={"age_months": facts.age_months})

    groups: dict[str, list[dict[str, str]]] = {g: [] for g in rules["diversity_groups"]}
    for f in facts.foods:
        if f.diversity_group in groups:
            groups[f.diversity_group].append(f.names)
    present = [g for g, foods in groups.items() if foods]

    targets = meal_targets(facts.age_months, rules)
    energy = facts.totals.get("energy_kcal") or 0.0
    energy_ratio = energy / targets["energy_kcal"] if targets.get("energy_kcal") else 0.0

    category = NutritionCategoryCode.LIMITED
    for code in ("balanced", "needs_improvement"):
        rule = rules["classification"][code]
        if len(present) >= rule["min_groups"] and energy_ratio >= rule["min_energy_ratio"]:
            category = NutritionCategoryCode(code)
            break

    strengths = [{"key": f"has_{g}", "params": {"foods": groups[g]}} for g in present]
    gaps = [{"key": f"missing_{g}"} for g in groups if g not in present]
    if energy_ratio < rules["recommendation_rules"]["portion_small_energy_ratio"]:
        gaps.append({"key": "energy_low"})
    for nutrient in rules["assessed_nutrients"]:
        value, target = facts.totals.get(nutrient), targets.get(nutrient)
        if value is None or not target:
            continue
        if value >= target * rules["nutrient_strength_ratio"]:
            strengths.append({"key": "nutrient_good", "params": {"nutrient": nutrient}})
        elif value < target * rules["nutrient_gap_ratio"]:
            gaps.append({"key": "nutrient_low", "params": {"nutrient": nutrient}})

    return ClassificationResult(category, strengths, gaps, common, facts={
        "age_months": facts.age_months, "age_band": age_band(facts.age_months, rules)["label"],
        "food_groups_present": present, "energy_ratio": round(energy_ratio, 2),
        "meal_targets": {k: round(v, 1) for k, v in targets.items()},
    })
