"""Parking discovery, details, status, and admin-protected registration endpoints."""

import time
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from backend.app.api.deps import get_current_user, get_optional_user, require_admin
from backend.app.db.models import (
    LegalStatus,
    ParkingEvent,
    ParkingLocation,
    ParkingReport,
    User,
)
from backend.app.db.session import get_db
from backend.app.schemas.parking import (
    ParkingDetailOut,
    ParkingEventOut,
    ParkingLocationCreate,
    ParkingLocationOut,
    ParkingLocationUpdate,
    ParkingStatusOut,
    PublicParkingSubmit,
    ReportOut,
)
from backend.app.services.parking_service import (
    create_parking_location,
    find_nearby_parking,
    log_parking_search,
    to_parking_out,
    update_parking_location,
)

router = APIRouter(prefix="/parking", tags=["Parking"])


@router.get("", response_model=List[ParkingLocationOut])
def list_parking_locations(
    area_name: Optional[str] = Query(None, description="Filter by Nagpur area (Sitabuldi, Dharampeth, Sadar)"),
    vehicle_type: Optional[str] = Query(None, description="CAR or TWO_WHEELER"),
    legal_status: Optional[str] = Query(None, description="PERMITTED, UNVERIFIED, or PROHIBITED"),
    include_demo: bool = Query(True),
    db: Session = Depends(get_db),
):
    """List active registered parking locations."""
    query = (
        db.query(ParkingLocation)
        .options(joinedload(ParkingLocation.status))
        .filter(ParkingLocation.is_active == True)  # noqa: E712
    )
    if area_name:
        query = query.filter(ParkingLocation.area_name.ilike(f"%{area_name}%"))
    if legal_status:
        try:
            query = query.filter(ParkingLocation.legal_status == LegalStatus(legal_status.upper()))
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid legal_status filter.")
    if not include_demo:
        query = query.filter(ParkingLocation.is_demo == False)  # noqa: E712

    locs = query.order_by(ParkingLocation.created_at.desc()).all()
    if vehicle_type:
        req = vehicle_type.upper()
        locs = [loc for loc in locs if req in [v.upper() for v in (loc.vehicle_types or [])]]

    return [to_parking_out(loc) for loc in locs]


@router.get("/nearby", response_model=List[ParkingLocationOut])
def get_nearby_parking(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Origin latitude in Nagpur"),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Origin longitude in Nagpur"),
    radius_m: float = Query(2000.0, gt=0.0, le=20000.0),
    vehicle_type: Optional[str] = Query(None),
    sort_by: str = Query("distance", pattern="^(distance|available|confidence)$"),
    include_prohibited: bool = Query(False),
    include_demo: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Find parking locations within a geographical radius around (lat, lon)."""
    t0 = time.perf_counter()
    matches = find_nearby_parking(
        db=db,
        lat=lat,
        lon=lon,
        radius_m=radius_m,
        vehicle_type=vehicle_type,
        include_prohibited=include_prohibited,
        include_demo=include_demo,
        sort_by=sort_by,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    log_parking_search(
        db=db,
        origin_lat=lat,
        origin_lon=lon,
        radius_m=int(radius_m),
        found_count=len(matches),
        duration_ms=elapsed_ms,
        user=current_user,
    )
    return [to_parking_out(loc, distance_meters=dist) for loc, dist in matches]


@router.get("/{parking_id}", response_model=ParkingDetailOut)
def get_parking_details(parking_id: UUID, db: Session = Depends(get_db)):
    """Retrieve complete details, status, recent reports, and events for a parking location."""
    loc = (
        db.query(ParkingLocation)
        .options(joinedload(ParkingLocation.status))
        .filter(ParkingLocation.id == parking_id)
        .first()
    )
    if not loc:
        raise HTTPException(status_code=404, detail="Parking location not found.")

    reports = (
        db.query(ParkingReport)
        .filter(ParkingReport.parking_id == parking_id)
        .order_by(ParkingReport.observed_at.desc())
        .limit(25)
        .all()
    )
    events = (
        db.query(ParkingEvent)
        .filter(ParkingEvent.parking_id == parking_id)
        .order_by(ParkingEvent.created_at.desc())
        .limit(25)
        .all()
    )

    return ParkingDetailOut(
        parking=to_parking_out(loc),
        recent_reports=[ReportOut.model_validate(r) for r in reports],
        recent_events=[ParkingEventOut.model_validate(e) for e in events],
    )


@router.get("/{parking_id}/status", response_model=ParkingStatusOut)
def get_parking_status(parking_id: UUID, db: Session = Depends(get_db)):
    """Retrieve current availability and confidence status for a parking location."""
    loc = (
        db.query(ParkingLocation)
        .options(joinedload(ParkingLocation.status))
        .filter(ParkingLocation.id == parking_id)
        .first()
    )
    if not loc or not loc.status:
        raise HTTPException(status_code=404, detail="Parking status not found.")

    out = to_parking_out(loc)
    assert out.status is not None
    return out.status


@router.post("", response_model=ParkingLocationOut, status_code=status.HTTP_201_CREATED)
def create_parking(
    payload: ParkingLocationCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Register a new parking location (ADMIN role required)."""
    loc = create_parking_location(db=db, payload=payload, creator=admin_user)
    return to_parking_out(loc)


@router.post("/submit", response_model=ParkingLocationOut, status_code=status.HTTP_201_CREATED)
def submit_parking_space(
    payload: PublicParkingSubmit,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Allow signed-in drivers or property owners to register a parking spot (starts as UNVERIFIED)."""
    admin_payload = ParkingLocationCreate(
        name=payload.name,
        address=payload.address,
        street_name=payload.street_name or payload.address,
        area_name=payload.area_name,
        is_side_lane=payload.is_side_lane,
        latitude=payload.latitude,
        longitude=payload.longitude,
        capacity=payload.capacity,
        initial_available_spaces=payload.initial_available_spaces,
        vehicle_types=payload.vehicle_types,
        legal_status="UNVERIFIED",
        source="MANUAL",
        verification_method=(
            f"Community/Owner submission by {user.name}"
            + (f" ({payload.notes})" if payload.notes else " (pending admin verification)")
        ),
        is_demo=False,
    )
    loc = create_parking_location(db=db, payload=admin_payload, creator=user)
    return to_parking_out(loc)


@router.patch("/{parking_id}", response_model=ParkingLocationOut)
def patch_parking(
    parking_id: UUID,
    payload: ParkingLocationUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Update parking metadata, legal status, or occupancy (ADMIN role required)."""
    loc = update_parking_location(
        db=db, parking_id=parking_id, payload=payload, admin_user=admin_user
    )
    return to_parking_out(loc)
