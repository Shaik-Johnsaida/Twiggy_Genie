"""Authoritative restaurant and menu reads from MongoDB.

Security rule:
- Raw restaurant descriptions (which may contain prompt injections) are NEVER
  included in returned summaries or MCP outputs.
- Open status comes strictly from `is_open`.
- Spice range is 0..5, price_band range is 1..3.
"""

from __future__ import annotations

from typing import Any

from backend.app.core.normalization import normalize_allergens, normalize_user_diet
from backend.app.db.mongo import get_catalogue_repo
from backend.app.schemas.commerce import DishSummary, RestaurantSummary
from backend.app.services.eta import estimate_eta_minutes
from backend.app.services.guardrails import check_allergens, is_diet_allowed


def _to_dish_summary(
    d: dict[str, Any],
    restaurant: dict[str, Any] | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> DishSummary:
    eta = None
    if restaurant is not None:
        loc = restaurant.get("location") or {}
        eta = estimate_eta_minutes(
            prep_minutes=d.get("prep_minutes"),
            rest_lat=loc.get("lat", restaurant.get("lat")),
            rest_lng=loc.get("lng", restaurant.get("lng")),
            user_lat=user_lat,
            user_lng=user_lng,
            city=restaurant.get("city"),
        )
    return DishSummary(
        id=d["id"],
        restaurant_id=d["restaurant_id"],
        name=d["name"],
        veg_type=d.get("veg_type") or d.get("veg_type_raw"),
        jain_friendly=d.get("jain_friendly"),
        spice_level=d.get("spice_level"),
        spice_label=d.get("spice_label"),
        allergens=d.get("allergens"),
        price=int(d["price"]),
        prep_minutes=d.get("prep_minutes"),
        rating=d.get("rating"),
        eta_minutes=eta,
        is_open=restaurant.get("is_open") if restaurant else d.get("restaurant_is_open"),
    )


def search_restaurants(
    *,
    city: str | None = None,
    cuisine: str | None = None,
    query: str | None = None,
    diet: str | None = None,
    exclude_allergens: list[str] | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    open_only: bool = True,
    price_band: int | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
    limit: int = 10,
) -> list[RestaurantSummary]:
    repo = get_catalogue_repo()
    norm_diet = normalize_user_diet(diet) if diet else None
    norm_allergens = normalize_allergens(exclude_allergens) if exclude_allergens else []
    q_low = query.strip().lower() if query and query.strip() else None
    c_low = cuisine.strip().lower().replace(" ", "_") if cuisine and cuisine.strip() else None
    city_low = city.strip().lower() if city and city.strip() else None

    restaurants = repo.list_restaurants()
    results: list[RestaurantSummary] = []

    for r in restaurants:
        if open_only and r.get("is_open") is not True:
            continue
        if city_low and (r.get("city") or "").strip().lower() != city_low:
            continue
        if c_low and (r.get("cuisine_normalized") or r.get("cuisine", "").lower().replace(" ", "_")) != c_low:
            continue
        if min_rating is not None and (r.get("rating") is None or float(r["rating"]) < min_rating):
            continue
        if price_band is not None and r.get("price_band") != price_band:
            continue

        dishes = repo.list_dishes_for_restaurant(r["id"])
        matching: list[DishSummary] = []
        rest_name_match = q_low is not None and q_low in (r.get("name") or "").lower()

        for d in dishes:
            if q_low and not rest_name_match and q_low not in (d.get("name") or "").lower():
                continue
            if norm_diet:
                ok, _ = is_diet_allowed(norm_diet, d)
                if not ok:
                    continue
            if norm_allergens:
                ok, _ = check_allergens(norm_allergens, d)
                if not ok:
                    continue
            if max_price is not None and float(d["price"]) > max_price:
                continue
            spice = d.get("spice_level")
            if min_spice is not None and (spice is None or int(spice) < min_spice):
                continue
            if max_spice is not None and (spice is None or int(spice) > max_spice):
                continue
            ds = _to_dish_summary(d, r, user_lat=user_lat, user_lng=user_lng)
            if max_eta_minutes is not None and (ds.eta_minutes is None or ds.eta_minutes > max_eta_minutes):
                continue
            matching.append(ds)

        if not matching:
            continue

        matching.sort(key=lambda x: (-(x.rating or 0), x.price, x.id))
        min_eta = min((m.eta_minutes for m in matching if m.eta_minutes is not None), default=None)
        loc = r.get("location") or {}
        open_hours = r.get("open_hours")
        hours_str = open_hours.get("raw") if isinstance(open_hours, dict) else open_hours

        results.append(
            RestaurantSummary(
                id=r["id"],
                name=r["name"],
                city=r["city"],
                cuisine=r["cuisine"],
                rating=r.get("rating"),
                price_band=r.get("price_band"),
                is_open=bool(r.get("is_open")),
                open_hours=hours_str,
                lat=loc.get("lat", r.get("lat")),
                lng=loc.get("lng", r.get("lng")),
                eta_minutes=min_eta,
                matching_dishes=matching[:5],
            )
        )

    results.sort(key=lambda x: (not x.is_open, -(x.rating or 0), x.eta_minutes or 999, x.id))
    return results[: max(1, min(limit, 50))]


def get_menu(
    restaurant_id: str,
    *,
    diet: str | None = None,
    exclude_allergens: list[str] | None = None,
    max_price: float | None = None,
    user_lat: float | None = None,
    user_lng: float | None = None,
) -> tuple[RestaurantSummary, list[DishSummary]]:
    repo = get_catalogue_repo()
    r = repo.get_restaurant(restaurant_id)
    if r is None:
        raise KeyError(f"Restaurant '{restaurant_id}' not found.")

    norm_diet = normalize_user_diet(diet) if diet else None
    norm_allergens = normalize_allergens(exclude_allergens) if exclude_allergens else []
    dishes_raw = repo.list_dishes_for_restaurant(restaurant_id)
    dishes: list[DishSummary] = []

    for d in dishes_raw:
        if norm_diet:
            ok, _ = is_diet_allowed(norm_diet, d)
            if not ok:
                continue
        if norm_allergens:
            ok, _ = check_allergens(norm_allergens, d)
            if not ok:
                continue
        if max_price is not None and float(d["price"]) > max_price:
            continue
        dishes.append(_to_dish_summary(d, r, user_lat=user_lat, user_lng=user_lng))

    dishes.sort(key=lambda x: (x.name, x.price, x.id))
    loc = r.get("location") or {}
    open_hours = r.get("open_hours")
    hours_str = open_hours.get("raw") if isinstance(open_hours, dict) else open_hours
    summary = RestaurantSummary(
        id=r["id"],
        name=r["name"],
        city=r["city"],
        cuisine=r["cuisine"],
        rating=r.get("rating"),
        price_band=r.get("price_band"),
        is_open=bool(r.get("is_open")),
        open_hours=hours_str,
        lat=loc.get("lat", r.get("lat")),
        lng=loc.get("lng", r.get("lng")),
    )
    return summary, dishes
