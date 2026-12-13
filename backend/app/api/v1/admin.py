"""Administrator routes for parking management, verification, moderation, and analytics."""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from backend.app.api.deps import require_admin
from backend.app.db.models import ParkingLocation, ParkingReport, User
from backend.app.db.session import get_db
from backend.app.schemas.parking import (
    ParkingLocationCreate,
    ParkingLocationOut,
    ParkingLocationUpdate,
    ReportOut,
)
from backend.app.services.analytics_service import compute_admin_dashboard_analytics
from backend.app.services.osm_importer import fetch_and_save_nagpur_osm
from backend.app.services.parking_service import (
    create_parking_location,
    to_parking_out,
    update_parking_location,
)

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/dashboard")
def get_admin_dashboard(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Return utilization, search analytics, and real vs demo breakdown (ADMIN only)."""
    return compute_admin_dashboard_analytics(db)


@router.get("/parking", response_model=List[ParkingLocationOut])
def admin_list_parking(
    include_inactive: bool = Query(True),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """List all parking locations for administration (ADMIN only)."""
    query = db.query(ParkingLocation).options(joinedload(ParkingLocation.status))
    if not include_inactive:
        query = query.filter(ParkingLocation.is_active == True)  # noqa: E712
    locs = query.order_by(ParkingLocation.created_at.desc()).all()
    return [to_parking_out(loc) for loc in locs]


@router.post("/parking", response_model=ParkingLocationOut, status_code=status.HTTP_201_CREATED)
def admin_create_parking(
    payload: ParkingLocationCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Register a verified or candidate parking location (ADMIN only)."""
    loc = create_parking_location(db=db, payload=payload, creator=admin_user)
    return to_parking_out(loc)


@router.patch("/parking/{parking_id}", response_model=ParkingLocationOut)
def admin_update_parking(
    parking_id: UUID,
    payload: ParkingLocationUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Edit parking details, verify legal status, or update occupancy (ADMIN only)."""
    loc = update_parking_location(
        db=db, parking_id=parking_id, payload=payload, admin_user=admin_user
    )
    return to_parking_out(loc)


@router.get("/reports", response_model=List[ReportOut])
def admin_list_reports(
    moderation_status: Optional[str] = Query(None, pattern="^(PENDING|ACCEPTED|REJECTED)$"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Review recent user, CV, and admin availability reports (ADMIN only)."""
    query = db.query(ParkingReport)
    if moderation_status:
        query = query.filter(ParkingReport.moderation_status == moderation_status)
    reports = query.order_by(ParkingReport.created_at.desc()).limit(100).all()
    return [ReportOut.model_validate(r) for r in reports]


@router.post("/import-osm")
def admin_trigger_osm_import(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Fetch OpenStreetMap parking features for Nagpur via Overpass and import as UNVERIFIED."""
    try:
        geojson = fetch_and_save_nagpur_osm()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Overpass OSM import unavailable: {exc}",
        )

    imported = 0
    skipped = 0
    for feat in geojson.get("features", []):
        props = feat.get("properties", {})
        osm_id = props.get("osm_id")
        if osm_id and db.query(ParkingLocation).filter(ParkingLocation.osm_id == osm_id).first():
            skipped += 1
            continue
        payload = ParkingLocationCreate(
            name=props["name"],
            address=props["address"],
            street_name=props.get("street_name"),
            area_name=props.get("area_name"),
            is_side_lane=bool(props.get("is_side_lane", False)),
            latitude=float(props["latitude"]),
            longitude=float(props["longitude"]),
            capacity=int(props.get("capacity", 0)),
            vehicle_types=props.get("vehicle_types", ["CAR", "TWO_WHEELER"]),
            legal_status=props.get("legal_status", "UNVERIFIED"),
            source="OSM",
            verification_method=props.get("verification_method"),
            osm_id=osm_id,
            is_demo=False,
        )
        create_parking_location(db=db, payload=payload, creator=admin_user)
        imported += 1

    return {
        "attribution": geojson.get("metadata", {}).get("attribution"),
        "imported": imported,
        "skipped_existing": skipped,
    }
