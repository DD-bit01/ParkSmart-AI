"""Navigation route endpoint backed by OpenStreetMap OSRM with graceful fallback."""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.db.models import ParkingLocation
from backend.app.db.session import get_db
from backend.app.schemas.parking import RouteResponse
from backend.app.services.navigation_service import fetch_osrm_route

router = APIRouter(prefix="/navigation", tags=["Navigation"])


@router.get("/route", response_model=RouteResponse)
async def get_navigation_route(
    origin_lat: float = Query(..., ge=-90.0, le=90.0),
    origin_lon: float = Query(..., ge=-180.0, le=180.0),
    parking_id: Optional[UUID] = Query(None),
    dest_lat: Optional[float] = Query(None, ge=-90.0, le=90.0),
    dest_lon: Optional[float] = Query(None, ge=-180.0, le=180.0),
    db: Session = Depends(get_db),
):
    """Fetch driving route between driver location and selected parking location."""
    if parking_id is not None:
        loc = db.query(ParkingLocation).filter(ParkingLocation.id == parking_id).first()
        if not loc:
            raise HTTPException(status_code=404, detail="Parking location not found.")
        target_lat = loc.latitude
        target_lon = loc.longitude
    elif dest_lat is not None and dest_lon is not None:
        target_lat = dest_lat
        target_lon = dest_lon
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide either parking_id or both dest_lat and dest_lon.",
        )

    route_data = await fetch_osrm_route(
        origin_lat=origin_lat,
        origin_lon=origin_lon,
        dest_lat=target_lat,
        dest_lon=target_lon,
    )
    return RouteResponse(**route_data)
