"""Pytest fixtures supporting real Postgres + MongoDB test DBs safely.

When `TEST_DATABASE_URL` and `TEST_MONGO_URL` are set in `.env`, tests run
against those SEPARATE test databases (strictly verified to be `*_test` so
production/shared databases are never dropped or modified).
Otherwise, tests fall back to isolated temp SQLite + in-memory catalogue.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env", override=False)

from backend.app.db.mongo import MongoCatalogueRepo, set_catalogue_repo
from backend.app.db.postgres import Base, init_engine
from backend.app.db.seed_mongo import seed_mongo
from backend.app.main import create_app


def _assert_safe_test_db_name(name: str, label: str) -> None:
    clean = name.strip().lstrip("/").lower()
    if not clean.endswith("_test"):
        raise RuntimeError(
            f"Safety abort: {label} database '{clean}' does not end with '_test'. "
            "Refusing to modify non-test database."
        )


class InMemoryCatalogueRepo:
    """Fallback test-only catalogue backed by the real 120 restaurants and 3,000 dishes."""

    def __init__(self, restaurants: list[dict[str, Any]], dishes: list[dict[str, Any]]):
        self._restaurants = {r["id"]: dict(r) for r in restaurants}
        self._dishes = {d["id"]: dict(d) for d in dishes}
        self._by_rest: dict[str, list[dict[str, Any]]] = {}
        for d in self._dishes.values():
            self._by_rest.setdefault(d["restaurant_id"], []).append(d)

    def get_restaurant(self, restaurant_id: str) -> dict[str, Any] | None:
        return self._restaurants.get(restaurant_id)

    def list_restaurants(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        return list(self._restaurants.values())

    def get_dish(self, dish_id: str) -> dict[str, Any] | None:
        return self._dishes.get(dish_id)

    def list_dishes_for_restaurant(self, restaurant_id: str) -> list[dict[str, Any]]:
        return list(self._by_rest.get(restaurant_id, []))

    def list_dishes(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        return list(self._dishes.values())

    def ping(self) -> bool:
        return True


@pytest.fixture(scope="session")
def dataset_repo():
    use_real = os.getenv("USE_REAL_TEST_DBS", "0").strip() == "1"
    test_mongo_url = os.getenv("TEST_MONGO_URL", "").strip() if use_real else ""
    test_mongo_db = os.getenv("TEST_MONGO_DB", "twiggy_test").strip()
    if test_mongo_url:
        _assert_safe_test_db_name(test_mongo_db, "TEST_MONGO_DB")
        repo = MongoCatalogueRepo(test_mongo_url, test_mongo_db)
        if (
            repo.restaurants.count_documents({}) != 120
            or repo.dishes.count_documents({}) != 3000
        ):
            seed_mongo(repo)
        set_catalogue_repo(repo)
        return repo

    eng = ROOT / "data" / "engineered"
    restaurants = json.loads((eng / "restaurants_engineered.json").read_text(encoding="utf-8"))
    dishes = json.loads((eng / "dishes_engineered.json").read_text(encoding="utf-8"))
    for d in dishes:
        d["veg_type"] = d.get("veg_type_raw") or d.get("diet_normalized")
    repo = InMemoryCatalogueRepo(restaurants, dishes)
    set_catalogue_repo(repo)
    return repo


@pytest.fixture()
def client(tmp_path: Path, dataset_repo, monkeypatch):
    from backend.app.core.rate_limit import reset_rate_limits

    reset_rate_limits()
    monkeypatch.setenv("JWT_SECRET", "pytest-only-secret-key-at-least-32-chars")
    use_real = os.getenv("USE_REAL_TEST_DBS", "0").strip() == "1"
    test_pg_url = os.getenv("TEST_DATABASE_URL", "").strip() if use_real else ""
    if test_pg_url:
        dbname = urlsplit(test_pg_url).path
        _assert_safe_test_db_name(dbname, "TEST_DATABASE_URL")
        engine = init_engine(test_pg_url)
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
    else:
        db_file = tmp_path / "test_twiggy.db"
        engine = init_engine(f"sqlite:///{db_file}")
        Base.metadata.create_all(bind=engine)

    app = create_app()
    with TestClient(app) as tc:
        yield tc
    engine.dispose()
