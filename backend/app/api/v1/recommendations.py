"""Intelligent Parking Recommendation endpoint."""

import time
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from backend.app.api.deps import get_optional_user
from backend.app.core.config import get_settings
from backend.app.db.models import ParkingLocation, User
from backend.app.db.session import get_db
from backend.app.schemas.parking import (
    RecommendationItemOut,
    RecommendationRequest,
    RecommendationResponse,
)
from backend.app.services.parking_service import log_parking_search, to_parking_out
from ml.recommendation.ranker import (
    CandidateParking,
    RecommendationWeights,
    rank_parking_candidates,
)

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])


def _enum_val(v) -> str:
    return v.value if hasattr(v, "value") else str(v)


@router.post("", response_model=RecommendationResponse)
def get_parking_recommendations(
    payload: RecommendationRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Score and rank nearby legal, available side-lane parking options."""
    t0 = time.perf_counter()
    settings = get_settings()

    query = (
        db.query(ParkingLocation)
        .options(joinedload(ParkingLocation.status))
        .filter(ParkingLocation.is_active == True)  # noqa: E712
    )
    if not payload.include_demo:
        query = query.filter(ParkingLocation.is_demo == False)  # noqa: E712
    locs = query.all()
    loc_by_id = {str(loc.id): loc for loc in locs}

    candidates = []
    for loc in locs:
        out = to_parking_out(loc)
        st = out.status
        candidates.append(
            CandidateParking(
                parking_id=str(loc.id),
                name=loc.name,
                latitude=loc.latitude,
                longitude=loc.longitude,
                capacity=loc.capacity,
                available_spaces=st.available_spaces if st else 0,
                confidence=st.confidence if st else 0.0,
                status_label=st.status_label if st else "UNKNOWN",
                legal_status=_enum_val(loc.legal_status),
                vehicle_types=list(loc.vehicle_types or []),
                is_side_lane=bool(loc.is_side_lane),
                is_active=bool(loc.is_active),
            )
        )

    weights = RecommendationWeights(
        distance=settings.REC_WEIGHT_DISTANCE,
        availability=settings.REC_WEIGHT_AVAILABILITY,
        confidence=settings.REC_WEIGHT_CONFIDENCE,
        legality=settings.REC_WEIGHT_LEGALITY,
    )
    ranked = rank_parking_candidates(
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        candidates=candidates,
        radius_meters=payload.radius_m,
        vehicle_type=payload.vehicle_type,
        exclude_stale=payload.exclude_stale,
        include_unverified=payload.include_unverified,
        weights=weights,
    )[: payload.limit]

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    selected_id = loc_by_id[ranked[0].parking_id].id if ranked else None
    log_parking_search(
        db=db,
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        radius_m=int(payload.radius_m),
        found_count=len(ranked),
        duration_ms=elapsed_ms,
        user=current_user,
        selected_parking_id=selected_id,
    )

    items = [
        RecommendationItemOut(
            parking=to_parking_out(loc_by_id[r.parking_id], distance_meters=r.distance_meters),
            distance_meters=r.distance_meters,
            score=r.score,
            distance_score=r.distance_score,
            availability_score=r.availability_score,
            confidence_score=r.confidence_score,
            legality_score=r.legality_score,
            is_verified_legal=r.is_verified_legal,
            warnings=r.warnings,
            reason=r.reason,
        )
        for r in ranked
    ]

    msg = None
    if not items:
        msg = (
            f"No eligible available parking found within {int(payload.radius_m)} m. "
            "Try increasing the search radius or changing vehicle filter."
        )

    return RecommendationResponse(
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        radius_m=payload.radius_m,
        total_candidates_evaluated=len(candidates),
        recommendations=items,
        message=msg,
    )
