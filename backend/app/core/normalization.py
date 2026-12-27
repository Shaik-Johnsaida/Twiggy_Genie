"""Shared normalization rules for allergens and diet.

Used identically for:
- dataset ingestion / seeding
- user signup and profile updates
- POST /api/eval/token
- guardrail validation at add_to_cart, preview_order, and place_order

Rules:
- Known allergen aliases are mapped to canonical singular dataset keys.
- Unrecognized allergens raise ValueError (never silently ignored).
- Missing allergen data (None) is preserved as None (unknown), never guessed.
"""

from __future__ import annotations

import re
from typing import Iterable

CANONICAL_ALLERGENS: frozenset[str] = frozenset(
    {"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"}
)

ALLERGEN_ALIASES: dict[str, str] = {
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "tree_nut": "tree_nut",
    "tree_nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nut": "tree_nut",
    "nuts": "tree_nut",
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "egg": "egg",
    "eggs": "egg",
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
}

CANONICAL_USER_DIETS: frozenset[str] = frozenset({"veg", "jain", "eggetarian", "nonveg"})
CANONICAL_DISH_DIETS: frozenset[str] = frozenset({"veg", "egg", "nonveg"})

_USER_DIET_ALIASES: dict[str, str] = {
    "veg": "veg",
    "vegetarian": "veg",
    "jain": "jain",
    "eggetarian": "eggetarian",
    "egg": "eggetarian",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
    "nonvegetarian": "nonveg",
    "non-vegetarian": "nonveg",
}

_DISH_DIET_ALIASES: dict[str, str] = {
    "veg": "veg",
    "vegetarian": "veg",
    "egg": "egg",
    "eggetarian": "egg",
    "nonveg": "nonveg",
    "non-veg": "nonveg",
    "non_veg": "nonveg",
}


def _clean_token(value: str) -> str:
    return re.sub(r"[\s\-]+", "_", value.strip().lower()).strip("_")


def normalize_allergen(raw: str) -> str:
    """Normalize a single allergen string or raise ValueError if unrecognized."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"Invalid empty allergen value: {raw!r}")
    key = _clean_token(raw)
    canonical = ALLERGEN_ALIASES.get(key)
    if canonical is None:
        allowed = ", ".join(sorted(CANONICAL_ALLERGENS))
        raise ValueError(
            f"Unrecognized allergen {raw!r}. Supported allergens: {allowed}"
        )
    return canonical


def normalize_allergens(raw: Iterable[str] | None) -> list[str] | None:
    """Normalize a collection of allergens.

    - Preserves None as None (unknown allergen metadata).
    - Rejects any unrecognized allergen with ValueError.
    - Returns a sorted deduplicated list of canonical allergen keys.
    """
    if raw is None:
        return None
    if isinstance(raw, (str, bytes)):
        raise ValueError("allergens must be a list of strings, not a bare string")
    result: set[str] = set()
    for item in raw:
        result.add(normalize_allergen(item))
    return sorted(result)


def normalize_user_diet(raw: str) -> str:
    """Normalize user profile diet to veg | jain | eggetarian | nonveg."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"Invalid diet value: {raw!r}")
    key = _clean_token(raw)
    canonical = _USER_DIET_ALIASES.get(key)
    if canonical is None:
        allowed = ", ".join(sorted(CANONICAL_USER_DIETS))
        raise ValueError(f"Unrecognized diet {raw!r}. Supported diets: {allowed}")
    return canonical


def normalize_dish_veg_type(raw: str | None) -> str | None:
    """Normalize dish veg_type to veg | egg | nonveg, preserving None as unknown."""
    if raw is None or not str(raw).strip():
        return None
    key = _clean_token(str(raw))
    canonical = _DISH_DIET_ALIASES.get(key)
    if canonical is None:
        raise ValueError(f"Unrecognized dish veg_type {raw!r}")
    return canonical
