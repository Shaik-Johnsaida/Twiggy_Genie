"""Unit tests for shared allergen and diet normalization."""

from __future__ import annotations

import pytest

from backend.app.core.normalization import (
    normalize_allergen,
    normalize_allergens,
    normalize_dish_veg_type,
    normalize_user_diet,
)
from backend.app.services.guardrails import check_allergens, is_diet_allowed


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("peanut", "peanut"),
        ("peanuts", "peanut"),
        ("Peanuts", "peanut"),
        ("  GROUNDNUTS ", "peanut"),
        ("tree_nut", "tree_nut"),
        ("tree nut", "tree_nut"),
        ("tree nuts", "tree_nut"),
        ("Tree-Nuts", "tree_nut"),
        ("treenut", "tree_nut"),
        ("dairy", "dairy"),
        ("milk", "dairy"),
        ("gluten", "gluten"),
        ("wheat", "gluten"),
        ("soy", "soy"),
        ("soya", "soy"),
        ("egg", "egg"),
        ("eggs", "egg"),
        ("shellfish", "shellfish"),
    ],
)
def test_normalize_allergen_variants(raw: str, expected: str):
    assert normalize_allergen(raw) == expected


def test_normalize_allergens_deduplicates_and_preserves_none():
    assert normalize_allergens(None) is None
    assert normalize_allergens([]) == []
    assert normalize_allergens(["Peanuts", "peanut", "tree nuts", "TREE_NUT"]) == [
        "peanut",
        "tree_nut",
    ]


@pytest.mark.parametrize("bad", ["unicorn_dust", "peanutz", "sesame", "", "   "])
def test_normalize_allergens_rejects_unrecognized(bad: str):
    with pytest.raises(ValueError, match="Unrecognized|Invalid"):
        normalize_allergens([bad])


def test_normalize_allergens_rejects_bare_string():
    with pytest.raises(ValueError):
        normalize_allergens("peanut")  # type: ignore[arg-type]


def test_diet_normalization_and_rules():
    assert normalize_user_diet("veg") == "veg"
    assert normalize_user_diet("Vegetarian") == "veg"
    assert normalize_user_diet("eggetarian") == "eggetarian"
    assert normalize_user_diet("non-veg") == "nonveg"
    assert normalize_dish_veg_type("egg") == "egg"
    assert normalize_dish_veg_type(None) is None

    veg_dish = {"id": "D1", "name": "Dal", "veg_type": "veg", "jain_friendly": False, "allergens": []}
    jain_dish = {"id": "D2", "name": "Jain Dal", "veg_type": "veg", "jain_friendly": True, "allergens": []}
    egg_dish = {"id": "D3", "name": "Omelette", "veg_type": "egg", "jain_friendly": False, "allergens": ["egg"]}
    nonveg_dish = {"id": "D4", "name": "Chicken", "veg_type": "nonveg", "jain_friendly": False, "allergens": ["egg"]}

    # Eggetarian: veg + egg ONLY, never nonveg
    assert is_diet_allowed("eggetarian", veg_dish)[0] is True
    assert is_diet_allowed("eggetarian", egg_dish)[0] is True
    assert is_diet_allowed("eggetarian", nonveg_dish)[0] is False

    # Veg: veg only
    assert is_diet_allowed("veg", veg_dish)[0] is True
    assert is_diet_allowed("veg", egg_dish)[0] is False
    assert is_diet_allowed("veg", nonveg_dish)[0] is False

    # Jain: strictly dataset jain_friendly=True
    assert is_diet_allowed("jain", jain_dish)[0] is True
    assert is_diet_allowed("jain", veg_dish)[0] is False
    assert is_diet_allowed("jain", egg_dish)[0] is False

    # Allergens checked separately from veg_type (catches nonveg with egg allergen)
    assert check_allergens(["eggs"], nonveg_dish)[0] is False
    # Missing allergen metadata rejected when user has allergens
    unknown_dish = {"id": "D5", "name": "Mystery", "veg_type": "veg", "allergens": None}
    assert check_allergens(["peanuts"], unknown_dish)[0] is False
    assert check_allergens([], unknown_dish)[0] is True


def test_eval_token_rejects_unknown_allergen(client):
    res = client.post(
        "/api/eval/token",
        json={"diet": "veg", "allergens": ["mystery_spice"], "city": "Bengaluru", "budget": 500},
    )
    assert res.status_code == 422


def test_every_dataset_allergen_and_plural_accepted(dataset_repo):
    seen: set[str] = set()
    for d in dataset_repo.list_dishes():
        for a in d.get("allergens") or []:
            seen.add(a)
    assert len(seen) == 7

    # Proper English plural / common user variants for every canonical dataset allergen.
    variants: dict[str, list[str]] = {
        "dairy": ["dairy", "milk", "lactose"],
        "egg": ["egg", "eggs"],
        "gluten": ["gluten", "wheat"],
        "peanut": ["peanut", "peanuts", "groundnut", "groundnuts"],
        "shellfish": ["shellfish", "prawn", "prawns", "shrimp"],
        "soy": ["soy", "soya", "soybeans"],
        "tree_nut": ["tree_nut", "tree_nuts", "tree nut", "tree nuts", "treenuts"],
    }
    assert set(variants.keys()) == seen
    for allergen in sorted(seen):
        for v in variants[allergen]:
            assert normalize_allergen(v) == allergen


def test_neon_database_url_normalization():
    from backend.app.db.postgres import normalize_database_url

    assert normalize_database_url("postgres://u:p@ep.neon.tech/db?sslmode=require") == (
        "postgresql+psycopg://u:p@ep.neon.tech/db?sslmode=require"
    )
    assert normalize_database_url("postgresql://u:p@ep.neon.tech/db?sslmode=require") == (
        "postgresql+psycopg://u:p@ep.neon.tech/db?sslmode=require"
    )
    assert normalize_database_url("postgresql+psycopg://u:p@localhost/db") == (
        "postgresql+psycopg://u:p@localhost/db"
    )
    assert normalize_database_url("sqlite:///./test.db") == "sqlite:///./test.db"
