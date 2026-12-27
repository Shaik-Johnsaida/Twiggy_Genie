"""Delivery ETA calculator: ETA = prep_minutes + distance-based travel time.

Uses the Haversine great-circle distance between restaurant (lat, lng) and
delivery (lat, lng), divided by average urban speed (default 20 km/h).
If user coordinates are unavailable, uses the restaurant city's centroid
as the approximate destination (clearly documented in ARCHITECTURE.md).
"""

from __future__ import annotations

import math

CITY_CENTROIDS: dict[str, tuple[float, float]] = {
    "bengaluru": (12.9716, 77.5946),
    "chennai": (13.0827, 80.2707),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "mumbai": (19.0760, 72.8777),
    "pune": (18.5204, 73.8567),
}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def estimate_eta_minutes(
    prep_minutes: int | None,
    rest_lat: float | None,
    rest_lng: float | None,
    user_lat: float | None,
    user_lng: float | None,
    city: str | None = None,
    avg_speed_kmh: float = 20.0,
) -> int | None:
    if prep_minutes is None or rest_lat is None or rest_lng is None:
        return None
    if user_lat is None or user_lng is None:
        centroid = CITY_CENTROIDS.get((city or "").strip().lower())
        if centroid is None:
            return None
        user_lat, user_lng = centroid
    km = haversine_km(rest_lat, rest_lng, user_lat, user_lng)
    travel_minutes = max(1, round((km / max(avg_speed_kmh, 1.0)) * 60))
    return int(prep_minutes) + int(travel_minutes)
