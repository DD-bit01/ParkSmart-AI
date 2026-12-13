"""Parking domain service: spatial discovery, availability recomputation, and moderation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload

from backend.app.core.config import get_settings
from backend.app.db.models import (
    DataSource,
    LegalStatus,
    ModerationStatus,
    ParkingEvent,
    ParkingLocation,
    ParkingReport,
    ParkingSearch,
    ParkingStatus,
    ReportSource,
    SearchOutcome,
    SourceSummary,
    StatusLabel,
    User,
)
from backend.app.schemas.parking import (
    ParkingLocationCreate,
    ParkingLocationOut,
    ParkingLocationUpdate,
    ParkingStatusOut,
    ReportCreate,
)
from ml.availability.confidence import (
    ConfidenceConfig,
    ObservationInput,
    evaluate_availability,
)
from ml.recommendation.ranker import haversine_meters


def _enum_val(val) -> str:
    return val.value if hasattr(val, "value") else str(val)


def to_parking_out(
    loc: ParkingLocation,
    distance_meters: Optional[float] = None,
) -> ParkingLocationOut:
    """Serialize ORM ParkingLocation + dynamic staleness check on status."""
    settings = get_settings()
    status_out: Optional[ParkingStatusOut] = None

    if loc.status is not None:
        st = loc.status
        updated = st.updated_at
        if updated.tzinfo is None:
            updated = updated.replace(tzinfo=timezone.utc)
        age_min = max(0.0, (datetime.now(timezone.utc) - updated).total_seconds() / 60.0)
        label = _enum_val(st.status_label)
        if age_min > settings.STALE_THRESHOLD_MINUTES and label != "UNKNOWN":
            label = "STALE"

        status_out = ParkingStatusOut(
            occupied_spaces=st.occupied_spaces,
            available_spaces=st.available_spaces,
            confidence=round(float(st.confidence), 1),
            source_summary=_enum_val(st.source_summary),
            updated_at=updated,
            status_label=label,
            is_simulated=bool(st.is_simulated),
        )

    return ParkingLocationOut(
        id=loc.id,
        name=loc.name,
        address=loc.address,
        street_name=loc.street_name,
        area_name=loc.area_name,
        is_side_lane=bool(loc.is_side_lane),
        latitude=float(loc.latitude),
        longitude=float(loc.longitude),
        capacity=int(loc.capacity),
        vehicle_types=list(loc.vehicle_types or []),
        legal_status=_enum_val(loc.legal_status),
        source=_enum_val(loc.source),
        verification_method=loc.verification_method,
        osm_id=loc.osm_id,
        is_active=bool(loc.is_active),
        is_demo=bool(loc.is_demo),
        created_at=loc.created_at,
        last_verified_at=loc.last_verified_at,
        status=status_out,
        distance_meters=round(distance_meters, 1) if distance_meters is not None else None,
        polygon_zones=loc.polygon_zones,
    )


def recompute_parking_status(db: Session, parking: ParkingLocation) -> ParkingStatus:
    """Recalculate ParkingStatus from all ACCEPTED reports using the Confidence Engine."""
    settings = get_settings()
    accepted_reports = (
        db.query(ParkingReport)
        .filter(
            ParkingReport.parking_id == parking.id,
            ParkingReport.moderation_status == ModerationStatus.ACCEPTED,
        )
        .order_by(ParkingReport.observed_at.desc())
        .limit(50)
        .all()
    )

    observations = [
        ObservationInput(
            available_spaces=min(parking.capacity, max(0, r.available_spaces)),
            source=_enum_val(r.source),
            observed_at=r.observed_at,
            reporter_key=(
                str(r.user_id)
                if r.user_id
                else (r.reporter_fingerprint or None)
            ),
        )
        for r in accepted_reports
    ]

    cfg = ConfidenceConfig(
        tau_minutes=settings.CONFIDENCE_TAU_MINUTES,
        stale_threshold_minutes=settings.STALE_THRESHOLD_MINUTES,
    )
    assessment = evaluate_availability(
        capacity=parking.capacity,
        observations=observations,
        config=cfg,
    )

    status_row = (
        db.query(ParkingStatus)
        .filter(ParkingStatus.parking_id == parking.id)
        .first()
    )
    old_available = status_row.available_spaces if status_row else None

    if status_row is None:
        status_row = ParkingStatus(
            parking_id=parking.id,
            is_simulated=bool(parking.is_demo),
        )
        db.add(status_row)

    status_row.available_spaces = assessment.available_spaces
    status_row.occupied_spaces = assessment.occupied_spaces
    status_row.confidence = assessment.confidence
    status_row.source_summary = SourceSummary(assessment.source_summary)
    status_row.status_label = StatusLabel(assessment.status_label)
    status_row.updated_at = assessment.latest_observed_at or datetime.now(timezone.utc)
    # Mark simulated only when no real non-demo report exists
    if not parking.is_demo:
        status_row.is_simulated = False

    if old_available != assessment.available_spaces:
        db.add(
            ParkingEvent(
                parking_id=parking.id,
                event_type="STATUS_RECOMPUTED",
                old_available=old_available,
                new_available=assessment.available_spaces,
            )
        )

    db.flush()
    return status_row


def find_nearby_parking(
    db: Session,
    lat: float,
    lon: float,
    radius_m: float = 2000.0,
    vehicle_type: Optional[str] = None,
    include_prohibited: bool = True,
    include_demo: bool = True,
    sort_by: str = "distance",
) -> List[Tuple[ParkingLocation, float]]:
    """Query nearby parking using PostGIS ST_DWithin on PostgreSQL or Haversine fallback on SQLite."""
    settings = get_settings()
    results: List[Tuple[ParkingLocation, float]] = []

    if settings.is_postgres:
        # PostGIS Geography distance query in meters
        sql = text(
            """
            SELECT id, ST_Distance(
                location,
                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
            ) AS dist_m
            FROM parking_locations
            WHERE is_active = true
              AND ST_DWithin(
                location,
                ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography,
                :radius_m
              )
            ORDER BY dist_m ASC
            """
        )
        rows = db.execute(sql, {"lat": lat, "lon": lon, "radius_m": radius_m}).fetchall()
        id_dist = {row[0]: float(row[1]) for row in rows}
        if id_dist:
            locs = (
                db.query(ParkingLocation)
                .options(joinedload(ParkingLocation.status))
                .filter(ParkingLocation.id.in_(list(id_dist.keys())))
                .all()
            )
            for loc in locs:
                results.append((loc, id_dist[loc.id]))
    else:
        locs = (
            db.query(ParkingLocation)
            .options(joinedload(ParkingLocation.status))
            .filter(ParkingLocation.is_active == True)  # noqa: E712
            .all()
        )
        for loc in locs:
            dist = haversine_meters(lat, lon, loc.latitude, loc.longitude)
            if dist <= radius_m:
                results.append((loc, dist))

    req_veh = vehicle_type.upper() if vehicle_type else None
    filtered: List[Tuple[ParkingLocation, float]] = []
    for loc, dist in results:
        if not include_demo and loc.is_demo:
            continue
        if not include_prohibited and _enum_val(loc.legal_status) == "PROHIBITED":
            continue
        if req_veh and req_veh not in [v.upper() for v in (loc.vehicle_types or [])]:
            continue
        filtered.append((loc, dist))

    if sort_by == "available":
        filtered.sort(
            key=lambda item: (
                -(item[0].status.available_spaces if item[0].status else 0),
                item[1],
            )
        )
    elif sort_by == "confidence":
        filtered.sort(
            key=lambda item: (
                -(item[0].status.confidence if item[0].status else 0.0),
                item[1],
            )
        )
    else:
        filtered.sort(key=lambda item: item[1])

    return filtered


def create_parking_location(
    db: Session,
    payload: ParkingLocationCreate,
    creator: Optional[User] = None,
) -> ParkingLocation:
    """Create a new parking location and optional initial status record."""
    if payload.osm_id:
        existing = (
            db.query(ParkingLocation)
            .filter(ParkingLocation.osm_id == payload.osm_id)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Parking location with osm_id '{payload.osm_id}' already exists.",
            )

    now = datetime.now(timezone.utc)
    legal = LegalStatus(payload.legal_status)
    loc = ParkingLocation(
        name=payload.name,
        address=payload.address,
        street_name=payload.street_name,
        area_name=payload.area_name,
        is_side_lane=payload.is_side_lane,
        location=ParkingLocation.point_wkt(payload.latitude, payload.longitude),
        latitude=payload.latitude,
        longitude=payload.longitude,
        capacity=payload.capacity,
        vehicle_types=payload.vehicle_types,
        legal_status=legal,
        source=DataSource(payload.source),
        verification_method=payload.verification_method,
        osm_id=payload.osm_id,
        is_active=True,
        is_demo=payload.is_demo,
        polygon_zones=payload.polygon_zones,
        last_verified_at=now if legal == LegalStatus.PERMITTED else None,
    )
    db.add(loc)
    db.flush()

    if payload.initial_available_spaces is not None:
        avail = min(payload.capacity, max(0, payload.initial_available_spaces))
        occ = max(0, payload.capacity - avail)
        rep = ParkingReport(
            user_id=creator.id if creator else None,
            parking_id=loc.id,
            available_spaces=avail,
            occupied_spaces=occ,
            source=ReportSource.ADMIN,
            observed_at=now,
            moderation_status=ModerationStatus.ACCEPTED,
            notes="Initial admin-verified count",
        )
        db.add(rep)
        db.flush()
        recompute_parking_status(db, loc)
    else:
        db.add(
            ParkingStatus(
                parking_id=loc.id,
                occupied_spaces=0,
                available_spaces=0,
                confidence=0.0,
                source_summary=SourceSummary.ADMIN,
                updated_at=now,
                status_label=StatusLabel.UNKNOWN,
                is_simulated=payload.is_demo,
            )
        )

    db.add(
        ParkingEvent(
            parking_id=loc.id,
            event_type="PARKING_CREATED",
            old_available=None,
            new_available=payload.initial_available_spaces,
        )
    )
    db.commit()
    db.refresh(loc)
    return loc


def update_parking_location(
    db: Session,
    parking_id: UUID,
    payload: ParkingLocationUpdate,
    admin_user: User,
) -> ParkingLocation:
    """Update parking metadata, legal verification, or admin occupancy override."""
    loc = (
        db.query(ParkingLocation)
        .options(joinedload(ParkingLocation.status))
        .filter(ParkingLocation.id == parking_id)
        .first()
    )
    if not loc:
        raise HTTPException(status_code=404, detail="Parking location not found.")

    update_data = payload.model_dump(exclude_unset=True)
    avail_override = update_data.pop("available_spaces_override", None)

    if "capacity" in update_data and avail_override is None:
        new_cap = update_data["capacity"]
        if loc.status and loc.status.available_spaces > new_cap:
            raise HTTPException(
                status_code=400,
                detail="New capacity cannot be lower than current available_spaces without updating occupancy.",
            )

    if avail_override is not None:
        target_cap = update_data.get("capacity", loc.capacity)
        if avail_override > target_cap:
            raise HTTPException(
                status_code=400,
                detail=f"available_spaces_override ({avail_override}) cannot exceed capacity ({target_cap}).",
            )

    for field, val in update_data.items():
        if field == "legal_status" and val is not None:
            setattr(loc, field, LegalStatus(val))
            if val == "PERMITTED":
                loc.last_verified_at = datetime.now(timezone.utc)
        else:
            setattr(loc, field, val)

    db.flush()

    if avail_override is not None:
        now = datetime.now(timezone.utc)
        rep = ParkingReport(
            user_id=admin_user.id,
            parking_id=loc.id,
            available_spaces=avail_override,
            occupied_spaces=max(0, loc.capacity - avail_override),
            source=ReportSource.ADMIN,
            observed_at=now,
            moderation_status=ModerationStatus.ACCEPTED,
            notes="Admin occupancy update",
        )
        db.add(rep)
        db.flush()
        recompute_parking_status(db, loc)

    db.commit()
    db.refresh(loc)
    return loc


def submit_availability_report(
    db: Session,
    payload: ReportCreate,
    user: Optional[User] = None,
    source_override: Optional[ReportSource] = None,
    image_path: Optional[str] = None,
) -> Tuple[ParkingReport, ParkingStatus]:
    """Validate and record a parking availability report, updating status."""
    loc = (
        db.query(ParkingLocation)
        .options(joinedload(ParkingLocation.status))
        .filter(ParkingLocation.id == payload.parking_id, ParkingLocation.is_active == True)  # noqa: E712
        .first()
    )
    if not loc:
        raise HTTPException(status_code=404, detail="Parking location not found.")

    if _enum_val(loc.legal_status) == "PROHIBITED":
        raise HTTPException(
            status_code=400,
            detail="Cannot report available parking for a PROHIBITED no-parking zone.",
        )

    if payload.available_spaces > loc.capacity:
        raise HTTPException(
            status_code=400,
            detail=f"available_spaces ({payload.available_spaces}) cannot exceed parking capacity ({loc.capacity}).",
        )

    if payload.occupied_spaces is not None and payload.occupied_spaces > loc.capacity:
        raise HTTPException(
            status_code=400,
            detail=f"occupied_spaces ({payload.occupied_spaces}) cannot exceed parking capacity ({loc.capacity}).",
        )

    obs_at = payload.observed_at or datetime.now(timezone.utc)
    if obs_at.tzinfo is None:
        obs_at = obs_at.replace(tzinfo=timezone.utc)

    source = source_override or (
        ReportSource.ADMIN if (user and _enum_val(user.role) == "ADMIN") else ReportSource.USER
    )

    occ = (
        payload.occupied_spaces
        if payload.occupied_spaces is not None
        else max(0, loc.capacity - payload.available_spaces)
    )

    report = ParkingReport(
        user_id=user.id if user else None,
        parking_id=loc.id,
        available_spaces=payload.available_spaces,
        occupied_spaces=occ,
        source=source,
        observed_at=obs_at,
        moderation_status=ModerationStatus.ACCEPTED,
        image_path=image_path,
        reporter_fingerprint=payload.reporter_fingerprint,
        notes=payload.notes,
    )
    db.add(report)
    db.flush()

    updated_status = recompute_parking_status(db, loc)
    db.commit()
    db.refresh(report)
    db.refresh(updated_status)
    return report, updated_status


def moderate_report(
    db: Session,
    report_id: UUID,
    moderation_status: str,
    notes: Optional[str] = None,
) -> Tuple[ParkingReport, ParkingStatus]:
    """Approve or reject a report and recompute parking availability status."""
    report = db.query(ParkingReport).filter(ParkingReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")

    report.moderation_status = ModerationStatus(moderation_status)
    if notes:
        report.notes = f"{report.notes + ' | ' if report.notes else ''}Admin: {notes}"

    loc = db.query(ParkingLocation).filter(ParkingLocation.id == report.parking_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Associated parking location not found.")

    db.flush()
    updated_status = recompute_parking_status(db, loc)
    db.commit()
    db.refresh(report)
    db.refresh(updated_status)
    return report, updated_status


def log_parking_search(
    db: Session,
    origin_lat: float,
    origin_lon: float,
    radius_m: int,
    found_count: int,
    duration_ms: float,
    user: Optional[User] = None,
    selected_parking_id: Optional[UUID] = None,
) -> ParkingSearch:
    """Persist search telemetry for utilization and search analytics."""
    outcome = SearchOutcome.FOUND if found_count > 0 else SearchOutcome.NOT_FOUND
    entry = ParkingSearch(
        user_id=user.id if user else None,
        origin=ParkingLocation.point_wkt(origin_lat, origin_lon),
        origin_lat=origin_lat,
        origin_lon=origin_lon,
        selected_parking_id=selected_parking_id,
        search_radius=max(1, int(radius_m)),
        outcome=outcome,
        search_duration_ms=round(duration_ms, 2),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
