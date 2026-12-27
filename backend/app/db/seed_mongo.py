"""Idempotent MongoDB seeder reading ./data/engineered/ (fallback to ./Dataset/).

Preserves original IDs (R001-R120, D0001-D3000) and normalizes allergens/diet
through the shared backend normalizer. Safe to rerun without creating duplicates.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pymongo import UpdateOne

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import get_settings
from backend.app.core.normalization import normalize_allergens, normalize_dish_veg_type
from backend.app.db.mongo import MongoCatalogueRepo


def load_engineered_docs() -> tuple[list[dict], list[dict]]:
    eng_dir = ROOT / "data" / "engineered"
    restaurants = json.loads((eng_dir / "restaurants_engineered.json").read_text(encoding="utf-8"))
    dishes = json.loads((eng_dir / "dishes_engineered.json").read_text(encoding="utf-8"))

    # Re-validate through the shared normalizer so DB state always obeys strict rules.
    for d in dishes:
        d["veg_type"] = normalize_dish_veg_type(d.get("veg_type_raw") or d.get("diet_normalized"))
        d["allergens"] = normalize_allergens(d.get("allergens"))
    return restaurants, dishes


def _batched_bulk_write(collection, ops: list[UpdateOne], batch_size: int = 500) -> None:
    for i in range(0, len(ops), batch_size):
        collection.bulk_write(ops[i : i + batch_size], ordered=False)


def seed_mongo(repo: MongoCatalogueRepo | None = None) -> dict[str, int]:
    settings = get_settings()
    target = repo or MongoCatalogueRepo(settings.mongo_url, settings.mongo_db)
    target.ensure_indexes()

    restaurants, dishes = load_engineered_docs()

    rest_ops = [UpdateOne({"id": r["id"]}, {"$set": r}, upsert=True) for r in restaurants]
    dish_ops = [UpdateOne({"id": d["id"]}, {"$set": d}, upsert=True) for d in dishes]

    if rest_ops:
        _batched_bulk_write(target.restaurants, rest_ops, batch_size=120)
    if dish_ops:
        _batched_bulk_write(target.dishes, dish_ops, batch_size=500)

    return {
        "restaurants": target.restaurants.count_documents({}),
        "dishes": target.dishes.count_documents({}),
    }


if __name__ == "__main__":
    counts = seed_mongo()
    print(f"Seeded MongoDB idempotently: {counts}")
