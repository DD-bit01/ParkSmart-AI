"""Analytics service for Admin Dashboard utilization, search telemetry, and benchmark."""

from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session, joinedload

from backend.app.db.models import (
    LegalStatus,
    ParkingLocation,
    ParkingReport,
    ParkingSearch,
    SearchOutcome,
)
from ml.experiments.benchmark_search import run_controlled_comparison
from ml.recommendation.ranker import CandidateParking


def _enum_val(v) -> str:
    return v.value if hasattr(v, "value") else str(v)


def compute_admin_dashboard_analytics(db: Session) -> Dict[str, Any]:
    """Compute real vs demo parking utilization, side-lane share, and search metrics."""
    locations: List[ParkingLocation] = (
        db.query(ParkingLocation)
        .options(joinedload(ParkingLocation.status))
        .filter(ParkingLocation.is_active == True)  # noqa: E712
        .all()
    )

    total_registered = len(locations)
    verified_locations = sum(
        1 for loc in locations if _enum_val(loc.legal_status) == LegalStatus.PERMITTED.value
    )
    unverified_locations = sum(
        1 for loc in locations if _enum_val(loc.legal_status) == LegalStatus.UNVERIFIED.value
    )
    prohibited_locations = sum(
        1 for loc in locations if _enum_val(loc.legal_status) == LegalStatus.PROHIBITED.value
    )
    demo_locations_count = sum(1 for loc in locations if loc.is_demo)
    real_locations_count = total_registered - demo_locations_count

    total_capacity = sum(loc.capacity for loc in locations)
    est_vacant = sum(loc.status.available_spaces if loc.status else 0 for loc in locations)
    est_occupied = sum(loc.status.occupied_spaces if loc.status else 0 for loc in locations)
    utilization_pct = (
        round((est_occupied / total_capacity) * 100.0, 1) if total_capacity > 0 else 0.0
    )

    side_lanes = [loc for loc in locations if loc.is_side_lane and loc.capacity > 0]
    side_lane_cap = sum(loc.capacity for loc in side_lanes)
    side_lane_occ = sum(loc.status.occupied_spaces if loc.status else 0 for loc in side_lanes)
    side_lane_utilization_pct = (
        round((side_lane_occ / side_lane_cap) * 100.0, 1) if side_lane_cap > 0 else 0.0
    )

    # Report counts
    total_reports = db.query(ParkingReport).count()
    pending_reports = (
        db.query(ParkingReport).filter(ParkingReport.moderation_status == "PENDING").count()
    )

    # Search metrics
    searches = db.query(ParkingSearch).all()
    total_searches = len(searches)
    found_searches = sum(
        1 for s in searches if _enum_val(s.outcome) == SearchOutcome.FOUND.value
    )
    search_success_rate = (
        round((found_searches / total_searches) * 100.0, 1) if total_searches > 0 else 0.0
    )
    durations = [s.search_duration_ms for s in searches if s.search_duration_ms is not None]
    avg_discovery_ms = round(sum(durations) / len(durations), 2) if durations else 0.0

    # Area breakdown (Sitabuldi, Dharampeth, Sadar, etc.)
    area_map: Dict[str, Dict[str, Any]] = {}
    for loc in locations:
        area = loc.area_name or "Other Nagpur"
        bucket = area_map.setdefault(
            area,
            {
                "area": area,
                "locations": 0,
                "verified": 0,
                "capacity": 0,
                "available": 0,
                "occupied": 0,
            },
        )
        bucket["locations"] += 1
        if _enum_val(loc.legal_status) == "PERMITTED":
            bucket["verified"] += 1
        bucket["capacity"] += loc.capacity
        if loc.status:
            bucket["available"] += loc.status.available_spaces
            bucket["occupied"] += loc.status.occupied_spaces

    # Controlled demonstration comparison (explicitly tagged as simulated)
    candidates = [
        CandidateParking(
            parking_id=str(loc.id),
            name=loc.name,
            latitude=loc.latitude,
            longitude=loc.longitude,
            capacity=loc.capacity,
            available_spaces=loc.status.available_spaces if loc.status else 0,
            confidence=loc.status.confidence if loc.status else 0.0,
            status_label=_enum_val(loc.status.status_label) if loc.status else "UNKNOWN",
            legal_status=_enum_val(loc.legal_status),
            vehicle_types=list(loc.vehicle_types or []),
            is_side_lane=bool(loc.is_side_lane),
            is_active=bool(loc.is_active),
        )
        for loc in locations
    ]
    benchmark = run_controlled_comparison(candidates)

    return {
        "summary": {
            "total_registered_locations": total_registered,
            "verified_parking_locations": verified_locations,
            "unverified_locations": unverified_locations,
            "prohibited_locations": prohibited_locations,
            "real_verified_locations": real_locations_count,
            "demo_locations": demo_locations_count,
            "total_registered_capacity": total_capacity,
            "estimated_vacant_spaces": est_vacant,
            "estimated_occupied_spaces": est_occupied,
            "parking_utilization_pct": utilization_pct,
            "side_lane_utilization_pct": side_lane_utilization_pct,
            "total_availability_reports": total_reports,
            "pending_moderation_reports": pending_reports,
            "total_searches": total_searches,
            "search_success_rate_pct": search_success_rate,
            "average_discovery_time_ms": avg_discovery_ms,
        },
        "data_integrity_notice": (
            f"{demo_locations_count} of {total_registered} active records are DEMO / SIMULATED records. "
            "No live municipal telemetry is claimed for simulated records."
        ),
        "area_breakdown": list(area_map.values()),
        "controlled_comparison": benchmark,
    }
