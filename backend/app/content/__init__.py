"""Reviewable content: nutrition rules and bilingual (English/Kinyarwanda) text templates."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_DIR = Path(__file__).parent


@lru_cache
def nutrition_rules() -> dict[str, Any]:
    return json.loads((_DIR / "nutrition_rules.json").read_text(encoding="utf-8"))


@lru_cache
def templates() -> dict[str, Any]:
    return json.loads((_DIR / "templates.json").read_text(encoding="utf-8"))


def render_finding(section: str, item: dict[str, Any], lang: str) -> str:
    """Render a stored finding such as {"key": "nutrient_low", "params": {"nutrient": "iron_mg"}}."""
    t = templates()
    entry = t[section][item["key"]]
    text = entry.get(lang) or entry["en"]
    params = dict(item.get("params") or {})
    if "nutrient" in params:
        params["nutrient"] = t["nutrients"].get(params["nutrient"], {}).get(lang, params["nutrient"])
    if "nutrients" in params:
        params["nutrients"] = ", ".join(t["nutrients"].get(n, {}).get(lang, n) for n in params["nutrients"])
    if isinstance(params.get("foods"), list):
        # Foods are stored as {"en": name_en, "rw": name_rw} so they render in either language.
        params["foods"] = ", ".join((f.get(lang) or f.get("en", "")) if isinstance(f, dict) else str(f)
                                    for f in params["foods"])
    return text.format(**params)
