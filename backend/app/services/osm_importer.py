"""OpenStreetMap Overpass API importer for Nagpur parking facilities.

Preserves OpenStreetMap ODbL attribution and stores raw + processed records.
Does NOT fabricate capacities or auto-classify unverified side lanes as PERMITTED.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

OVERPASS_NAGPUR_QUERY = """
[out:json][timeout:60];
(
  area["name"="Nagpur"]["boundary"="administrative"]->.searchArea;
  nwr["amenity"="parking"](area.searchArea);
  nwr["amenity"="motorcycle_parking"](area.searchArea);
  nwr["amenity"="parking_space"](area.searchArea);
);
out center tags;
""".strip()

# Fallback bounding box covering Nagpur urban core (Sitabuldi, Dharampeth, Sadar, Civil Lines, etc.)
OVERPASS_NAGPUR_BBOX_QUERY = """
[out:json][timeout:60];
(
  nwr["amenity"="parking"](21.08,79.02,21.21,79.16);
  nwr["amenity"="motorcycle_parking"](21.08,79.02,21.21,79.16);
  nwr["amenity"="parking_space"](21.08,79.02,21.21,79.16);
);
out center tags;
""".strip()


def _parse_capacity(raw_cap: Optional[str]) -> int:
    """Parse OSM capacity tag if integer; returns 0 when unknown (never fabricated)."""
    if not raw_cap:
        return 0
    digits = "".join(ch for ch in str(raw_cap) if ch.isdigit())
    if not digits:
        return 0
    try:
        return max(0, int(digits))
    except ValueError:
        return 0


def _infer_vehicle_types(tags: Dict[str, Any]) -> List[str]:
    amenity = tags.get("amenity", "")
    if amenity == "motorcycle_parking":
        return ["TWO_WHEELER"]
    types = []
    if tags.get("motorcar", "yes") != "no":
        types.append("CAR")
    if tags.get("motorcycle", "yes") != "no":
        types.append("TWO_WHEELER")
    return types or ["CAR", "TWO_WHEELER"]


def _infer_area_name(lat: float, lon: float, tags: Dict[str, Any]) -> str:
    addr = " ".join(
        str(tags.get(k, "")) for k in ("addr:suburb", "addr:street", "name", "addr:full")
    ).lower()
    if "sitabuldi" in addr or (21.138 <= lat <= 21.150 and 79.078 <= lon <= 79.092):
        return "Sitabuldi"
    if "dharampeth" in addr or (21.134 <= lat <= 21.148 and 79.055 <= lon <= 79.074):
        return "Dharampeth"
    if "sadar" in addr or (21.154 <= lat <= 21.168 and 79.072 <= lon <= 79.088):
        return "Sadar"
    return tags.get("addr:suburb") or "Nagpur"


def transform_overpass_elements(elements: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Convert raw Overpass elements into GeoJSON FeatureCollection with ODbL attribution."""
    features = []
    seen_ids = set()
    for el in elements:
        el_type = el.get("type", "node")
        el_id = el.get("id")
        osm_id = f"{el_type}/{el_id}"
        if osm_id in seen_ids:
            continue
        seen_ids.add(osm_id)

        center = el.get("center") or {}
        lat = el.get("lat") if el.get("lat") is not None else center.get("lat")
        lon = el.get("lon") if el.get("lon") is not None else center.get("lon")
        if lat is None or lon is None:
            continue

        tags = el.get("tags") or {}
        access_tag = str(tags.get("access", "")).lower()
        if access_tag in {"private", "no"}:
            legal_status = "PROHIBITED"
        else:
            # Strict integrity: OSM discovery starts as UNVERIFIED until local field/admin check
            legal_status = "UNVERIFIED"

        name = tags.get("name") or (
            f"OSM {tags.get('amenity', 'parking').replace('_', ' ').title()} ({osm_id})"
        )
        street = tags.get("addr:street") or tags.get("street") or "Nagpur Road Network"
        area_name = _infer_area_name(float(lat), float(lon), tags)
        address_parts = [tags.get("addr:housenumber"), street, area_name, "Nagpur, Maharashtra"]
        address = ", ".join([p for p in address_parts if p])

        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
                "properties": {
                    "osm_id": osm_id,
                    "name": name,
                    "address": address,
                    "street_name": street,
                    "area_name": area_name,
                    "is_side_lane": tags.get("parking") == "street_side",
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "capacity": _parse_capacity(tags.get("capacity")),
                    "vehicle_types": _infer_vehicle_types(tags),
                    "legal_status": legal_status,
                    "source": "OSM",
                    "verification_method": "OpenStreetMap Overpass import (unverified field status)",
                    "is_demo": False,
                    "osm_tags": tags,
                },
            }
        )

    return {
        "type": "FeatureCollection",
        "metadata": {
            "attribution": "© OpenStreetMap contributors (ODbL)",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "count": len(features),
        },
        "features": features,
    }


DEFAULT_OVERPASS_MIRRORS = [
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]


def fetch_and_save_nagpur_osm(
    overpass_url: Optional[str] = None,
    raw_path: Path = Path("data/raw/nagpur_osm_parking.json"),
    processed_path: Path = Path("data/processed/nagpur_osm_parking_processed.json"),
    timeout_sec: float = 35.0,
) -> Dict[str, Any]:
    """Query Overpass API mirrors for Nagpur parking nodes/ways and write raw + processed GeoJSON."""
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    processed_path.parent.mkdir(parents=True, exist_ok=True)

    urls = [overpass_url] if overpass_url else DEFAULT_OVERPASS_MIRRORS
    headers = {"User-Agent": "ParkSmart-AI-Nagpur-MVP/1.0 (https://github.com/DD-bit01/ParkSmart-AI)"}
    last_err: Optional[Exception] = None
    raw_data: Optional[Dict[str, Any]] = None

    with httpx.Client(timeout=timeout_sec, headers=headers) as client:
        for url in urls:
            try:
                resp = client.post(url, data={"data": OVERPASS_NAGPUR_BBOX_QUERY})
                resp.raise_for_status()
                candidate = resp.json()
                if "elements" in candidate and "error" not in candidate:
                    raw_data = candidate
                    break
            except Exception as exc:
                last_err = exc
                continue

    if raw_data is None:
        raise RuntimeError(f"All Overpass mirrors failed or rejected query: {last_err}")

    raw_path.write_text(json.dumps(raw_data, indent=2), encoding="utf-8")
    processed = transform_overpass_elements(raw_data.get("elements", []))
    processed_path.write_text(json.dumps(processed, indent=2), encoding="utf-8")
    return processed


if __name__ == "__main__":
    result = fetch_and_save_nagpur_osm()
    print(f"Fetched {result['metadata']['count']} OSM parking features in Nagpur.")
