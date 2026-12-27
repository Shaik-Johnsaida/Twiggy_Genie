"""MongoDB client and catalogue repository (authoritative source for restaurants & dishes)."""

from __future__ import annotations

from typing import Any, Protocol

from backend.app.core.config import get_settings


class CatalogueRepo(Protocol):
    def get_restaurant(self, restaurant_id: str) -> dict[str, Any] | None: ...
    def list_restaurants(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]: ...
    def get_dish(self, dish_id: str) -> dict[str, Any] | None: ...
    def list_dishes_for_restaurant(self, restaurant_id: str) -> list[dict[str, Any]]: ...
    def list_dishes(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]: ...
    def ping(self) -> bool: ...


class MongoCatalogueRepo:
    def __init__(self, mongo_url: str, db_name: str):
        from pymongo import MongoClient

        self._client = MongoClient(mongo_url, serverSelectionTimeoutMS=5000)
        self._db = self._client[db_name]
        self.restaurants = self._db["restaurants"]
        self.dishes = self._db["dishes"]

    def ensure_indexes(self) -> None:
        self.restaurants.create_index("id", unique=True)
        self.restaurants.create_index([("city", 1), ("cuisine_normalized", 1), ("is_open", 1)])
        self.dishes.create_index("id", unique=True)
        self.dishes.create_index([("restaurant_id", 1), ("veg_type", 1), ("price", 1)])

    def get_restaurant(self, restaurant_id: str) -> dict[str, Any] | None:
        return self.restaurants.find_one({"id": restaurant_id}, {"_id": 0})

    def list_restaurants(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        query = filters or {}
        return list(self.restaurants.find(query, {"_id": 0}))

    def get_dish(self, dish_id: str) -> dict[str, Any] | None:
        return self.dishes.find_one({"id": dish_id}, {"_id": 0})

    def list_dishes_for_restaurant(self, restaurant_id: str) -> list[dict[str, Any]]:
        return list(self.dishes.find({"restaurant_id": restaurant_id}, {"_id": 0}))

    def list_dishes(self, filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        query = filters or {}
        return list(self.dishes.find(query, {"_id": 0}))

    def ping(self) -> bool:
        try:
            self._client.admin.command("ping")
            return True
        except Exception:
            return False


_repo: CatalogueRepo | None = None


def set_catalogue_repo(repo: CatalogueRepo) -> None:
    """Allow tests or startup hooks to inject a repository instance."""
    global _repo
    _repo = repo


def get_catalogue_repo() -> CatalogueRepo:
    global _repo
    if _repo is None:
        settings = get_settings()
        if not settings.mongo_url:
            raise RuntimeError("MONGO_URL is not configured in environment variables.")
        _repo = MongoCatalogueRepo(settings.mongo_url, settings.mongo_db)
    return _repo
