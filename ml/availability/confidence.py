"""Parking Availability Confidence Engine.

Calculates reliability (0-100) and fresh/stale status from recent parking reports using:
- Exponential time decay: F = exp(-t / tau)
- Source reliability weights (configurable initial assumptions: ADMIN=1.0, CV=0.8, USER=0.7)
- Independent reporter deduplication (same user/fingerprint is NOT double-counted)
- Inter-report agreement scoring
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Sequence


DEFAULT_SOURCE_WEIGHTS: Dict[str, float] = {
    "ADMIN": 1.0,
    "CV": 0.8,
    "USER": 0.7,
}


@dataclass(frozen=True)
class ObservationInput:
    """Single accepted availability observation."""

    available_spaces: int
    source: str  # "ADMIN" | "CV" | "USER"
    observed_at: datetime
    reporter_key: Optional[str] = None  # user_id or fingerprint for independence deduplication


@dataclass(frozen=True)
class ConfidenceConfig:
    """Configurable parameters for availability confidence calculation."""

    tau_minutes: float = 90.0
    stale_threshold_minutes: float = 180.0
    source_weights: Dict[str, float] = field(
        default_factory=lambda: dict(DEFAULT_SOURCE_WEIGHTS)
    )


@dataclass(frozen=True)
class AvailabilityAssessment:
    """Computed parking availability state and reliability score."""

    available_spaces: int
    occupied_spaces: int
    confidence: float
    status_label: str  # AVAILABLE | FULL | STALE | UNKNOWN
    source_summary: str  # USER | ADMIN | CV | HYBRID
    latest_observed_at: Optional[datetime]
    independent_report_count: int
    agreement_score: float


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def deduplicate_independent_reports(
    observations: Sequence[ObservationInput],
) -> List[ObservationInput]:
    """Keep only the most recent observation per distinct reporter identity.

    Prevents a single user submitting repeated reports from inflating confidence.
    """
    sorted_obs = sorted(observations, key=lambda o: _ensure_utc(o.observed_at), reverse=True)
    seen_keys = set()
    independent: List[ObservationInput] = []

    for idx, obs in enumerate(sorted_obs):
        if obs.reporter_key:
            key = f"{obs.source}:{obs.reporter_key}"
            if key in seen_keys:
                continue
            seen_keys.add(key)
        else:
            # Anonymous report without identity is treated individually by timestamp bucket
            key = f"anon:{obs.source}:{idx}"
            seen_keys.add(key)
        independent.append(obs)

    return independent


def evaluate_availability(
    capacity: int,
    observations: Sequence[ObservationInput],
    now: Optional[datetime] = None,
    config: Optional[ConfidenceConfig] = None,
) -> AvailabilityAssessment:
    """Compute estimated availability, confidence (0-100), and status label."""
    cfg = config or ConfidenceConfig()
    ref_now = _ensure_utc(now or datetime.now(timezone.utc))

    if capacity <= 0 or not observations:
        return AvailabilityAssessment(
            available_spaces=0,
            occupied_spaces=max(0, capacity),
            confidence=0.0,
            status_label="UNKNOWN",
            source_summary="ADMIN",
            latest_observed_at=None,
            independent_report_count=0,
            agreement_score=0.0,
        )

    independent = deduplicate_independent_reports(observations)
    latest_time = max(_ensure_utc(o.observed_at) for o in independent)
    latest_age_min = max(0.0, (ref_now - latest_time).total_seconds() / 60.0)

    weights: List[float] = []
    values: List[float] = []
    decays: List[float] = []
    source_types = set()

    for obs in independent:
        age_min = max(0.0, (ref_now - _ensure_utc(obs.observed_at)).total_seconds() / 60.0)
        decay = math.exp(-age_min / cfg.tau_minutes)
        src_weight = cfg.source_weights.get(obs.source.upper(), 0.7)
        eff_weight = max(1e-6, decay * src_weight)

        clamped_avail = float(min(capacity, max(0, obs.available_spaces)))
        weights.append(eff_weight)
        values.append(clamped_avail)
        decays.append(decay)
        source_types.add(obs.source.upper())

    total_weight = sum(weights)
    weighted_mean = sum(w * v for w, v in zip(weights, values)) / total_weight
    est_available = int(round(min(capacity, max(0.0, weighted_mean))))
    est_occupied = max(0, capacity - est_available)

    # Agreement factor: 1.0 when independent reports agree; penalized on spread/conflict
    if len(values) == 1:
        agreement = 1.0
    else:
        weighted_var = sum(w * ((v - weighted_mean) ** 2) for w, v in zip(weights, values)) / total_weight
        std_dev = math.sqrt(weighted_var)
        norm_spread = std_dev / max(1.0, float(capacity))
        agreement = max(0.25, 1.0 - min(0.75, norm_spread * 1.5))

    # Base reliability from strongest fresh observation + corroboration bonus
    best_single_strength = max(
        (math.exp(-max(0.0, (ref_now - _ensure_utc(o.observed_at)).total_seconds() / 60.0) / cfg.tau_minutes)
         * cfg.source_weights.get(o.source.upper(), 0.7))
        for o in independent
    )
    corroboration_bonus = min(0.18, 0.06 * max(0, len(independent) - 1))

    raw_confidence = (best_single_strength * 0.85 + corroboration_bonus) * agreement * 100.0
    confidence = round(min(100.0, max(0.0, raw_confidence)), 1)

    if len(source_types) > 1:
        source_summary = "HYBRID"
    else:
        sole = next(iter(source_types))
        source_summary = sole if sole in {"USER", "ADMIN", "CV"} else "USER"

    if latest_age_min > cfg.stale_threshold_minutes:
        status_label = "STALE"
    elif est_available <= 0:
        status_label = "FULL"
    else:
        status_label = "AVAILABLE"

    return AvailabilityAssessment(
        available_spaces=est_available,
        occupied_spaces=est_occupied,
        confidence=confidence,
        status_label=status_label,
        source_summary=source_summary,
        latest_observed_at=latest_time,
        independent_report_count=len(independent),
        agreement_score=round(agreement, 3),
    )
