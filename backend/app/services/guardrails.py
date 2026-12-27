"""Backend-enforced safety guardrails (never rely on LLM prompts alone).

Checks:
- Restaurant open status (only from authoritative `is_open`)
- Diet compatibility (`veg`, `jain`, `eggetarian`, `nonveg`)
- Allergens (checked separately from `veg_type`; unknown allergens rejected when user has allergens)
- Budget (against final total including delivery fee)
- High-value order threshold (> ₹2,000 requires second explicit confirmation)
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from backend.app.core.normalization import normalize_allergens, normalize_dish_veg_type, normalize_user_diet
from backend.app.schemas.commerce import SafetyCheck


class GuardrailViolation(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def check_restaurant_open(restaurant: dict[str, Any]) -> None:
    if restaurant.get("is_open") is not True:
        raise GuardrailViolation(
            "RESTAURANT_CLOSED",
            f"Restaurant {restaurant.get('name', restaurant.get('id'))} is currently closed and cannot take orders.",
        )


def is_diet_allowed(user_diet: str, dish: dict[str, Any]) -> tuple[bool, str]:
    diet = normalize_user_diet(user_diet)
    veg_type = normalize_dish_veg_type(dish.get("veg_type") or dish.get("veg_type_raw"))
    jain_flag = dish.get("jain_friendly")

    if veg_type is None:
        return False, f"Dish {dish.get('id')} has unknown diet classification."

    if diet == "veg":
        if veg_type != "veg":
            return False, f"'{dish.get('name')}' ({dish.get('id')}) is {veg_type}, not vegetarian."
        return True, "Vegetarian: checked"

    if diet == "eggetarian":
        if veg_type not in ("veg", "egg"):
            return False, f"'{dish.get('name')}' ({dish.get('id')}) is {veg_type}, not allowed for eggetarian diet."
        return True, "Eggetarian: checked"

    if diet == "jain":
        if veg_type != "veg" or jain_flag is not True:
            return False, f"'{dish.get('name')}' ({dish.get('id')}) is not marked Jain-friendly."
        return True, "Jain-friendly: checked"

    return True, "Non-veg: allowed"


def check_allergens(user_allergens: list[str], dish: dict[str, Any]) -> tuple[bool, str]:
    norm_user = normalize_allergens(user_allergens) or []
    if not norm_user:
        return True, "No user allergens configured"

    raw_dish_allergens = dish.get("allergens")
    if raw_dish_allergens is None:
        return False, f"Allergen data is missing for '{dish.get('name')}' ({dish.get('id')}); rejected for safety."

    norm_dish = set(normalize_allergens(raw_dish_allergens) or [])
    conflicts = sorted(set(norm_user).intersection(norm_dish))
    if conflicts:
        joined = ", ".join(conflicts)
        return False, f"'{dish.get('name')}' ({dish.get('id')}) contains restricted allergen(s): {joined}."
    return True, f"No {', '.join(norm_user)}: checked"


def validate_dish_for_user(
    dish: dict[str, Any],
    restaurant: dict[str, Any],
    user_diet: str,
    user_allergens: list[str],
) -> list[SafetyCheck]:
    check_restaurant_open(restaurant)

    diet_ok, diet_msg = is_diet_allowed(user_diet, dish)
    if not diet_ok:
        raise GuardrailViolation("DIET_VIOLATION", diet_msg)

    allergen_ok, allergen_msg = check_allergens(user_allergens, dish)
    if not allergen_ok:
        raise GuardrailViolation("ALLERGEN_VIOLATION", allergen_msg)

    return [
        SafetyCheck(check="restaurant_open", passed=True, detail=f"{restaurant.get('name')} is open"),
        SafetyCheck(check="diet", passed=True, detail=diet_msg),
        SafetyCheck(check="allergens", passed=True, detail=allergen_msg),
    ]


def evaluate_budget(total_amount: Decimal, budget: Decimal, high_value_threshold: int = 2000) -> tuple[bool, bool, SafetyCheck]:
    within = total_amount <= budget
    high_value = total_amount > Decimal(str(high_value_threshold))
    detail = (
        f"Total ₹{total_amount:.2f} within budget ₹{budget:.2f}"
        if within
        else f"Total ₹{total_amount:.2f} exceeds budget ₹{budget:.2f}"
    )
    return within, high_value, SafetyCheck(check="budget", passed=within, detail=detail)
