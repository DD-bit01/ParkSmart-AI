"""Controlled Demonstration Experiment: Traditional Search vs. ParkSmart AI.

Compares simulated search distance and cruising time across Nagpur corridors
(Sitabuldi, Dharampeth, Sadar). All outputs are explicitly tagged as SIMULATION.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from ml.recommendation.ranker import CandidateParking, haversine_meters, rank_parking_candidates


@dataclass(frozen=True)
class ComparisonResult:
    scenario_name: str
    origin_lat: float
    origin_lon: float
    traditional_cruising_distance_m: float
    traditional_estimated_time_min: float
    parksmart_distance_m: float
    parksmart_estimated_time_min: float
    recommended_parking_name: str
    is_simulated: bool = True


def run_controlled_comparison(candidates: List[CandidateParking]) -> Dict[str, object]:
    """Compare main-road cruising fallback vs. direct side-lane routing via ParkSmart AI."""
    corridors = [
        ("Sitabuldi Main Road Peak", 21.1449, 79.0846, 1350.0, 9.5),
        ("Dharampeth WHC Road Peak", 21.1422, 79.0645, 1180.0, 8.2),
        ("Sadar Residency Road Peak", 21.1609, 79.0802, 1050.0, 7.4),
    ]

    comparisons: List[Dict[str, object]] = []
    for name, lat, lon, trad_dist_m, trad_time_min in corridors:
        ranked = rank_parking_candidates(
            origin_lat=lat,
            origin_lon=lon,
            candidates=candidates,
            radius_meters=2000.0,
        )
        if ranked:
            best = ranked[0]
            # Urban peak side-lane speed ~18 km/h (300 m/min) + 1.0 min bay entry
            ps_time = round((best.distance_meters / 300.0) + 1.0, 1)
            ps_dist = best.distance_meters
            rec_name = best.name
        else:
            ps_dist = trad_dist_m
            ps_time = trad_time_min
            rec_name = "None found within radius"

        comparisons.append(
            {
                "scenario_name": name,
                "traditional_cruising_distance_m": trad_dist_m,
                "traditional_estimated_time_min": trad_time_min,
                "parksmart_distance_m": ps_dist,
                "parksmart_estimated_time_min": ps_time,
                "recommended_parking_name": rec_name,
                "is_simulated": True,
            }
        )

    return {
        "disclaimer": "CONTROLLED SIMULATION: Values represent modeled hackathon demonstration scenarios, not empirical municipal traffic measurements.",
        "scenarios": comparisons,
    }
