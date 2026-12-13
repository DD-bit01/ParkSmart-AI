"""Navigation service integrating OSRM routing API with resilient fallback."""

from __future__ import annotations

from typing import Any, Dict

import httpx

from backend.app.core.config import get_settings
from ml.recommendation.ranker import haversine_meters


async def fetch_osrm_route(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    timeout_sec: float = 8.0,
) -> Dict[str, Any]:
    """Fetch driving route geometry, distance, and duration from OSRM.

    Falls back gracefully to straight-line Haversine estimate if OSRM is unavailable.
    """
    settings = get_settings()
    external_links = {
        "google_maps": (
            f"https://www.google.com/maps/dir/?api=1"
            f"&origin={origin_lat},{origin_lon}&destination={dest_lat},{dest_lon}&travelmode=driving"
        ),
        "openstreetmap": (
            f"https://www.openstreetmap.org/directions?engine=fossgis_osrm_car"
            f"&route={origin_lat}%2C{origin_lon}%3B{dest_lat}%2C{dest_lon}"
        ),
    }

    url = (
        f"{settings.OSRM_BASE_URL.rstrip('/')}/route/v1/driving/"
        f"{origin_lon},{origin_lat};{dest_lon},{dest_lat}"
    )
    params = {"overview": "full", "geometries": "geojson"}

    try:
        async with httpx.AsyncClient(timeout=timeout_sec) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()

        routes = data.get("routes") or []
        if data.get("code") == "Ok" and routes:
            route = routes[0]
            return {
                "provider": "OSRM",
                "service_available": True,
                "origin_lat": origin_lat,
                "origin_lon": origin_lon,
                "dest_lat": dest_lat,
                "dest_lon": dest_lon,
                "distance_meters": round(float(route["distance"]), 1),
                "duration_seconds": round(float(route["duration"]), 1),
                "geometry": route["geometry"],
                "external_links": external_links,
                "warning": None,
            }
    except Exception:
        pass

    # Resilient fallback when external OSRM service is unreachable or rate-limited
    straight_dist = haversine_meters(origin_lat, origin_lon, dest_lat, dest_lon)
    # Approximate city road factor 1.3x at 20 km/h (~5.55 m/s)
    est_road_dist = round(straight_dist * 1.3, 1)
    est_duration = round(est_road_dist / 5.55, 1)

    return {
        "provider": "FALLBACK_STRAIGHT_LINE",
        "service_available": False,
        "origin_lat": origin_lat,
        "origin_lon": origin_lon,
        "dest_lat": dest_lat,
        "dest_lon": dest_lon,
        "distance_meters": est_road_dist,
        "duration_seconds": est_duration,
        "geometry": {
            "type": "LineString",
            "coordinates": [
                [origin_lon, origin_lat],
                [dest_lon, dest_lat],
            ],
        },
        "external_links": external_links,
        "warning": (
            "External OSRM routing service is currently unavailable; "
            "displaying estimated straight-line path. Use external navigation links for turn-by-turn guidance."
        ),
    }
