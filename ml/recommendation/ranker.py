"""Intelligent Parking Recommendation Engine.

Ranks verified and candidate side-lane parking locations using configurable scoring:
    Score = 0.30 * D + 0.30 * A + 0.25 * C + 0.15 * L

Hard safety & integrity rules:
- PROHIBITED locations are never recommended.
- FULL locations (available_spaces <= 0 or status_label == FULL) are excluded.
- UNVERIFIED locations are never presented as confirmed legal parking (lower legality score + warning).
- STALE locations are excluded when exclude_stale=True, or explicitly flagged and down-weighted.
- Distance is computed geographically via Haversine formula.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Sequence


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two WGS84 points in meters."""
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


@dataclass(frozen=True)
class RecommendationWeights:
    """Configurable recommendation scoring weights."""

    distance: float = 0.30
    availability: float = 0.30
    confidence: float = 0.25
    legality: float = 0.15


@dataclass(frozen=True)
class CandidateParking:
    """Input representation of a parking location for ranking."""

    parking_id: str
    name: str
    latitude: float
    longitude: float
    capacity: int
    available_spaces: int
    confidence: float
    status_label: str  # AVAILABLE | FULL | STALE | UNKNOWN
    legal_status: str  # PERMITTED | UNVERIFIED | PROHIBITED
    vehicle_types: Sequence[str]
    is_side_lane: bool = True
    is_active: bool = True


@dataclass(frozen=True)
class RankedParking:
    """Ranked recommendation with score breakdown and driver-facing explanation."""

    parking_id: str
    name: str
    distance_meters: float
    score: float
    distance_score: float
    availability_score: float
    confidence_score: float
    legality_score: float
    is_verified_legal: bool
    warnings: List[str]
    reason: str


def rank_parking_candidates(
    origin_lat: float,
    origin_lon: float,
    candidates: Sequence[CandidateParking],
    radius_meters: float = 2000.0,
    vehicle_type: Optional[str] = None,
    exclude_stale: bool = False,
    include_unverified: bool = True,
    weights: Optional[RecommendationWeights] = None,
) -> List[RankedParking]:
    """Filter and rank candidate parking locations in Nagpur."""
    w = weights or RecommendationWeights()
    req_vehicle = vehicle_type.upper() if vehicle_type else None
    results: List[RankedParking] = []

    for c in candidates:
        if not c.is_active:
            continue
        # Rule 1: Prohibited parking is NEVER recommended
        if c.legal_status == "PROHIBITED":
            continue
        # Rule 2: Unverified filtering option
        if not include_unverified and c.legal_status == "UNVERIFIED":
            continue
        # Rule 3: Exclude full or zero-capacity locations
        if c.capacity <= 0 or c.available_spaces <= 0 or c.status_label == "FULL":
            continue
        # Rule 4: Vehicle compatibility check
        if req_vehicle and req_vehicle not in [v.upper() for v in c.vehicle_types]:
            continue
        # Rule 5: Stale filter if requested
        if exclude_stale and c.status_label == "STALE":
            continue

        dist_m = haversine_meters(origin_lat, origin_lon, c.latitude, c.longitude)
        if dist_m > radius_meters:
            continue

        # Normalized component scores [0, 100]
        d_score = max(0.0, min(100.0, (1.0 - (dist_m / max(1.0, radius_meters))) * 100.0))

        free_ratio = c.available_spaces / max(1, c.capacity)
        # Blend ratio + absolute free bays (capped at 15 bays for full absolute credit)
        abs_bonus = min(1.0, c.available_spaces / 15.0)
        a_score = (0.60 * free_ratio + 0.40 * abs_bonus) * 100.0
        if c.status_label in {"STALE", "UNKNOWN"}:
            a_score *= 0.45  # Down-weight uncertain availability

        c_score = max(0.0, min(100.0, c.confidence))

        if c.legal_status == "PERMITTED":
            l_score = 100.0
            is_verified = True
        else:
            # Unverified locations are strictly penalized and flagged
            l_score = 30.0
            is_verified = False

        total_score = (
            w.distance * d_score
            + w.availability * a_score
            + w.confidence * c_score
            + w.legality * l_score
        )

        warnings: List[str] = []
        if not is_verified:
            warnings.append("Unverified location — check local parking signage before parking.")
        if c.status_label == "STALE":
            warnings.append("Availability not recently verified.")
        elif c.status_label == "UNKNOWN":
            warnings.append("Live availability unknown.")

        reason_parts = [f"{int(round(dist_m))} m away", f"{c.available_spaces} spaces"]
        if c.is_side_lane:
            reason_parts.append("side-lane off main road")
        if is_verified:
            reason_parts.append("verified legal parking")
        else:
            reason_parts.append("unverified legality")

        results.append(
            RankedParking(
                parking_id=c.parking_id,
                name=c.name,
                distance_meters=round(dist_m, 1),
                score=round(total_score, 2),
                distance_score=round(d_score, 1),
                availability_score=round(a_score, 1),
                confidence_score=round(c_score, 1),
                legality_score=round(l_score, 1),
                is_verified_legal=is_verified,
                warnings=warnings,
                reason=", ".join(reason_parts).capitalize(),
            )
        )

    results.sort(key=lambda r: (-r.score, r.distance_meters))
    return results
