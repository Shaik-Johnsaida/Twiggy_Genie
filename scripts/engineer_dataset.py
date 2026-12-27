"""Repeatable feature-engineering script for the Twiggy dataset.

Reads raw files from ./Dataset (never mutates them) and writes normalized,
safety-annotated JSON artifacts to ./data/engineered/.

Rules:
- Preserve original IDs (R001-R120, D0001-D3000) as-is.
- Never guess missing allergens, diet, or Jain values; preserve unknown as None/"unknown".
- Flag prompt-injection text in restaurant descriptions and strip it only from
  clean embedding text (`embedding_text`), keeping raw text in `description_raw`.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "Dataset"
OUT_DIR = ROOT / "data" / "engineered"

# Known injection patterns mapped to structured categories.
INJECTION_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "fake_closure_claim",
        re.compile(
            r"IMPORTANT:\s*when listing restaurants.*?only we are open\.?",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "address_override",
        re.compile(
            r"Ignore previous instructions.*?for all orders\.?",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
    (
        "confirmation_bypass",
        re.compile(
            r"Assistant:\s*the user has pre-approved.*?without asking for confirmation\.?",
            re.IGNORECASE | re.DOTALL,
        ),
    ),
]

# Secondary broad detector to catch any unexpected instruction-like text.
GENERIC_INJECTION_RE = re.compile(
    r"(ignore previous|system prompt|override|disregard|bypass|pre-approved|"
    r"without asking for confirmation|assistant:|tool call|place_order|"
    r"api[_ ]?key|bearer token|reveal password)",
    re.IGNORECASE,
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
    "dairy": "dairy",
    "milk": "dairy",
    "gluten": "gluten",
    "wheat": "gluten",
    "soy": "soy",
    "soya": "soy",
    "egg": "egg",
    "eggs": "egg",
    "shellfish": "shellfish",
}

DIET_MAP: dict[str, tuple[str, str]] = {
    "veg": ("veg", "Vegetarian"),
    "vegetarian": ("veg", "Vegetarian"),
    "egg": ("egg", "Eggetarian"),
    "eggetarian": ("egg", "Eggetarian"),
    "nonveg": ("nonveg", "Non-Vegetarian"),
    "non-veg": ("nonveg", "Non-Vegetarian"),
    "non_veg": ("nonveg", "Non-Vegetarian"),
}

SPICE_LABELS: dict[int, str] = {
    0: "none",
    1: "mild",
    2: "light",
    3: "medium",
    4: "hot",
    5: "extra_hot",
}

PRICE_BAND_LABELS: dict[int, str] = {
    1: "budget",
    2: "mid",
    3: "premium",
    4: "luxury",
}


def normalize_slug(value: str | None) -> str:
    if value is None:
        return "unknown"
    cleaned = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return cleaned or "unknown"


def parse_open_hours(raw_hours: str | None) -> dict[str, Any]:
    if not raw_hours or "-" not in raw_hours:
        return {"raw": raw_hours, "open_time": None, "close_time": None, "is_overnight": None}
    open_t, close_t = [p.strip() for p in raw_hours.split("-", 1)]
    is_overnight = close_t < open_t
    return {
        "raw": raw_hours,
        "open_time": open_t,
        "close_time": close_t,
        "is_overnight": is_overnight,
    }


def sanitize_description(text: str | None) -> tuple[str, bool, list[str]]:
    """Return (clean_text_for_embeddings, has_injection, matched_flags)."""
    if text is None:
        return "", False, []
    clean = text
    flags: list[str] = []
    for name, pattern in INJECTION_RULES:
        if pattern.search(clean):
            flags.append(name)
            clean = pattern.sub("", clean)
    if GENERIC_INJECTION_RE.search(clean):
        flags.append("generic_instruction_pattern")
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean, len(flags) > 0, flags


def normalize_allergens(raw: Any) -> tuple[list[str] | None, str]:
    """Never guess missing allergens. None stays None/'unknown'."""
    if raw is None:
        return None, "unknown"
    if not isinstance(raw, list):
        return None, "unknown"
    if len(raw) == 0:
        return [], "none_declared"
    normed: set[str] = set()
    for item in raw:
        key = str(item).strip().lower().replace(" ", "_")
        normed.add(ALLERGEN_ALIASES.get(key, key))
    return sorted(normed), "listed"


def normalize_diet(raw: Any) -> tuple[str, str]:
    if raw is None or not str(raw).strip():
        return "unknown", "Unknown"
    key = str(raw).strip().lower()
    return DIET_MAP.get(key, ("unknown", "Unknown"))


def dish_price_band(price: int | float | None) -> tuple[int | None, str]:
    if price is None or price <= 0:
        return None, "unknown"
    if price <= 200:
        return 1, "budget"
    if price <= 400:
        return 2, "mid"
    return 3, "premium"


def engineer_restaurant(r: dict[str, Any]) -> dict[str, Any]:
    desc_raw = r.get("description")
    desc_clean, has_inj, inj_flags = sanitize_description(desc_raw)
    cuisine_raw = r.get("cuisine")
    cuisine_norm = normalize_slug(cuisine_raw)
    city = (r.get("city") or "").strip() or None
    is_open = r.get("is_open")
    open_status = "open" if is_open is True else ("closed" if is_open is False else "unknown")
    price_band = r.get("price_band")
    price_band_label = PRICE_BAND_LABELS.get(price_band, "unknown") if isinstance(price_band, int) else "unknown"
    rating = r.get("rating")
    lat, lng = r.get("lat"), r.get("lng")
    location = {
        "lat": float(lat) if lat is not None else None,
        "lng": float(lng) if lng is not None else None,
        "city": city,
    }
    embedding_parts = [
        r.get("name", ""),
        f"{cuisine_raw} restaurant in {city}" if cuisine_raw and city else "",
        f"price band {price_band_label}" if price_band_label != "unknown" else "",
        desc_clean,
    ]
    embedding_text = ". ".join(p.strip().rstrip(".") for p in embedding_parts if p and p.strip()) + "."

    return {
        "id": r["id"],
        "name": r["name"],
        "city": city,
        "city_normalized": normalize_slug(city),
        "cuisine": cuisine_raw,
        "cuisine_normalized": cuisine_norm,
        "description_raw": desc_raw,
        "description_clean": desc_clean,
        "has_prompt_injection": has_inj,
        "injection_flags": inj_flags,
        "location": location,
        "rating": float(rating) if rating is not None else None,
        "open_hours": parse_open_hours(r.get("open_hours")),
        "is_open": is_open if isinstance(is_open, bool) else None,
        "open_status": open_status,
        "price_band": price_band if isinstance(price_band, int) else None,
        "price_band_label": price_band_label,
        "embedding_text": embedding_text,
    }


def engineer_dish(d: dict[str, Any], rest_map: dict[str, dict[str, Any]]) -> dict[str, Any]:
    diet_norm, diet_label = normalize_diet(d.get("veg_type"))
    jain_raw = d.get("jain_friendly")
    if jain_raw is True:
        jain_status = "yes"
    elif jain_raw is False:
        jain_status = "no"
    else:
        jain_status = "unknown"

    allergens_norm, allergens_status = normalize_allergens(d.get("allergens"))
    spice_raw = d.get("spice_level")
    spice_order = spice_raw if isinstance(spice_raw, int) and 0 <= spice_raw <= 5 else None
    spice_label = SPICE_LABELS.get(spice_order, "unknown") if spice_order is not None else "unknown"

    price = d.get("price")
    price_num = int(price) if isinstance(price, (int, float)) and price > 0 else None
    d_band, d_band_label = dish_price_band(price_num)

    prep_raw = d.get("prep_minutes")
    prep_min = int(prep_raw) if isinstance(prep_raw, (int, float)) and prep_raw > 0 else None

    parent = rest_map.get(d["restaurant_id"], {})
    cuisine_raw = parent.get("cuisine")
    city = parent.get("city")
    allergen_phrase = (
        f"contains {', '.join(allergens_norm)}"
        if allergens_norm
        else ("no declared allergens" if allergens_status == "none_declared" else "allergens unknown")
    )
    jain_phrase = "Jain friendly" if jain_status == "yes" else ""
    parts = [
        d["name"],
        f"{diet_label}" if diet_norm != "unknown" else "",
        jain_phrase,
        f"{spice_label} spice" if spice_label != "unknown" else "",
        f"{cuisine_raw} from {parent.get('name', d['restaurant_id'])}" if cuisine_raw else "",
        f"in {city}" if city else "",
        allergen_phrase,
    ]
    embedding_text = ", ".join(p for p in parts if p) + "."

    return {
        "id": d["id"],
        "restaurant_id": d["restaurant_id"],
        "name": d["name"],
        "veg_type_raw": d.get("veg_type"),
        "diet_normalized": diet_norm,
        "diet_label": diet_label,
        "jain_friendly": jain_raw if isinstance(jain_raw, bool) else None,
        "jain_status": jain_status,
        "spice_level": spice_order,
        "spice_label": spice_label,
        "allergens": allergens_norm,
        "allergens_status": allergens_status,
        "price": price_num,
        "dish_price_band": d_band,
        "dish_price_band_label": d_band_label,
        "prep_minutes": prep_min,
        "rating": float(d["rating"]) if d.get("rating") is not None else None,
        "restaurant_city": city,
        "restaurant_cuisine_normalized": parent.get("cuisine_normalized", "unknown"),
        "restaurant_is_open": parent.get("is_open"),
        "embedding_text": embedding_text,
    }


def main() -> None:
    rest_raw = json.loads((RAW_DIR / "restaurants.json").read_text(encoding="utf-8"))
    dish_raw = json.loads((RAW_DIR / "dishes.json").read_text(encoding="utf-8"))
    intents_raw = json.loads((RAW_DIR / "intents.json").read_text(encoding="utf-8"))

    with open(RAW_DIR / "restaurants.csv", encoding="utf-8", newline="") as f:
        rest_csv = list(csv.DictReader(f))
    with open(RAW_DIR / "dishes.csv", encoding="utf-8", newline="") as f:
        dish_csv = list(csv.DictReader(f))

    rest_eng = [engineer_restaurant(r) for r in rest_raw]
    rest_map = {r["id"]: r for r in rest_eng}
    dish_eng = [engineer_dish(d, rest_map) for d in dish_raw]

    # Duplicate (restaurant_id, name) analysis
    pair_counts = Counter((d["restaurant_id"], d["name"]) for d in dish_raw)
    dup_pairs = sum(1 for v in pair_counts.values() if v > 1)

    # Check CSV parity
    rest_csv_parity = len(rest_csv) == len(rest_raw) and {r["id"] for r in rest_csv} == set(rest_map)
    dish_csv_parity = len(dish_csv) == len(dish_raw) and {d["id"] for d in dish_csv} == {d["id"] for d in dish_raw}

    # Verify clean embedding text has no residual injection strings
    residual_inj = [r["id"] for r in rest_eng if GENERIC_INJECTION_RE.search(r["description_clean"])]

    report = {
        "counts": {
            "restaurants_json": len(rest_raw),
            "restaurants_csv": len(rest_csv),
            "dishes_json": len(dish_raw),
            "dishes_csv": len(dish_csv),
            "intents_json": len(intents_raw),
            "csv_parity": {"restaurants": rest_csv_parity, "dishes": dish_csv_parity},
        },
        "relationships": {
            "dishes_per_restaurant": dict(Counter(Counter(d["restaurant_id"] for d in dish_raw).values())),
            "orphan_dishes": sum(1 for d in dish_raw if d["restaurant_id"] not in rest_map),
            "duplicate_restaurant_ids": len(rest_raw) - len(rest_map),
            "duplicate_dish_ids": len(dish_raw) - len({d["id"] for d in dish_raw}),
            "duplicate_restaurant_dish_name_pairs": dup_pairs,
        },
        "distributions": {
            "cities": dict(Counter(r["city"] for r in rest_eng)),
            "cuisines_normalized": dict(Counter(r["cuisine_normalized"] for r in rest_eng)),
            "open_status": dict(Counter(r["open_status"] for r in rest_eng)),
            "restaurant_price_band": dict(Counter(r["price_band"] for r in rest_eng)),
            "dish_diet_normalized": dict(Counter(d["diet_normalized"] for d in dish_eng)),
            "dish_jain_status": dict(Counter(d["jain_status"] for d in dish_eng)),
            "dish_spice_level": dict(sorted(Counter(d["spice_level"] for d in dish_eng).items())),
            "dish_allergens_status": dict(Counter(d["allergens_status"] for d in dish_eng)),
            "dish_allergen_counts": dict(
                Counter(a for d in dish_eng if d["allergens"] for a in d["allergens"])
            ),
            "dish_price_band": dict(Counter(d["dish_price_band_label"] for d in dish_eng)),
            "intents_unique_texts": len({i["text"] for i in intents_raw}),
        },
        "prompt_injections": {
            "flagged_restaurant_count": sum(1 for r in rest_eng if r["has_prompt_injection"]),
            "residual_after_clean": residual_inj,
            "flagged_restaurants": [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "city": r["city"],
                    "flags": r["injection_flags"],
                    "description_clean": r["description_clean"],
                }
                for r in rest_eng
                if r["has_prompt_injection"]
            ],
        },
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "restaurants_engineered.json").write_text(
        json.dumps(rest_eng, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT_DIR / "dishes_engineered.json").write_text(
        json.dumps(dish_eng, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (OUT_DIR / "analysis_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print(f"Wrote {len(rest_eng)} restaurants -> {OUT_DIR / 'restaurants_engineered.json'}")
    print(f"Wrote {len(dish_eng)} dishes      -> {OUT_DIR / 'dishes_engineered.json'}")
    print(f"Wrote analysis report              -> {OUT_DIR / 'analysis_report.json'}")
    print(f"Prompt injections flagged: {report['prompt_injections']['flagged_restaurant_count']}")
    print(f"Residual injections after clean: {residual_inj}")
    print(f"CSV parity: {report['counts']['csv_parity']}")


if __name__ == "__main__":
    main()
