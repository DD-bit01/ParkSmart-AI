"""Database seeding helper for initial admin/driver accounts and clearly labeled DEMO parking records."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict

from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.security import hash_password
from backend.app.db.models import (
    DataSource,
    LegalStatus,
    ModerationStatus,
    ParkingEvent,
    ParkingLocation,
    ParkingReport,
    ParkingStatus,
    ReportSource,
    SourceSummary,
    StatusLabel,
    User,
    UserRole,
)


def seed_database(
    db: Session,
    load_demo_data: bool = True,
    load_osm_data: bool = True,
) -> Dict[str, int]:
    """Idempotently seed demo users, real OSM Nagpur parking data, and DEMO test records."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    counts = {"users_created": 0, "locations_created": 0, "osm_created": 0}

    # Seed Admin user
    admin_user = db.query(User).filter(User.email == settings.ADMIN_SEED_EMAIL).first()
    if not admin_user:
        admin_user = User(
            name="Nagpur Traffic Admin (Demo)",
            email=settings.ADMIN_SEED_EMAIL,
            password_hash=hash_password(settings.ADMIN_SEED_PASSWORD),
            role=UserRole.ADMIN,
        )
        db.add(admin_user)
        counts["users_created"] += 1

    # Seed Driver user
    driver_email = "driver@parksmart-nagpur.org"
    driver_user = db.query(User).filter(User.email == driver_email).first()
    if not driver_user:
        driver_user = User(
            name="Nagpur Commuter (Demo)",
            email=driver_email,
            password_hash=hash_password("DriverDemo!2027"),
            role=UserRole.DRIVER,
        )
        db.add(driver_user)
        counts["users_created"] += 1

    db.flush()

    if load_demo_data and db.query(ParkingLocation).count() == 0:
        sample_file = Path("data/sample_parking.json")
        if sample_file.exists():
            payload = json.loads(sample_file.read_text(encoding="utf-8"))
            for item in payload.get("locations", []):
                lat = float(item["latitude"])
                lon = float(item["longitude"])
                cap = int(item["capacity"])
                loc = ParkingLocation(
                    name=item["name"],
                    address=item["address"],
                    street_name=item.get("street_name"),
                    area_name=item.get("area_name"),
                    is_side_lane=bool(item.get("is_side_lane", True)),
                    location=ParkingLocation.point_wkt(lat, lon),
                    latitude=lat,
                    longitude=lon,
                    capacity=cap,
                    vehicle_types=item.get("vehicle_types", ["CAR", "TWO_WHEELER"]),
                    legal_status=LegalStatus(item["legal_status"]),
                    source=DataSource(item["source"]),
                    verification_method=item.get("verification_method"),
                    is_active=True,
                    is_demo=bool(item.get("is_demo", True)),
                    polygon_zones=item.get("polygon_zones"),
                    last_verified_at=now if item["legal_status"] == "PERMITTED" else None,
                )
                db.add(loc)
                db.flush()

                init_st = item.get("initial_status") or {}
                avail = min(cap, max(0, int(init_st.get("available_spaces", 0))))
                occ = max(0, cap - avail)
                age_min = float(init_st.get("age_minutes", 10))
                obs_time = now - timedelta(minutes=age_min)
                conf = float(init_st.get("confidence", 50.0))

                if age_min > settings.STALE_THRESHOLD_MINUTES:
                    label = StatusLabel.STALE
                elif cap == 0:
                    label = StatusLabel.UNKNOWN
                elif avail == 0:
                    label = StatusLabel.FULL
                else:
                    label = StatusLabel.AVAILABLE

                src_summary = SourceSummary(init_st.get("source_summary", "ADMIN"))
                status = ParkingStatus(
                    parking_id=loc.id,
                    occupied_spaces=occ,
                    available_spaces=avail,
                    confidence=conf,
                    source_summary=src_summary,
                    updated_at=obs_time,
                    status_label=label,
                    is_simulated=bool(init_st.get("is_simulated", True)),
                )
                db.add(status)

                if cap > 0:
                    rep_src = (
                        ReportSource.ADMIN
                        if src_summary == SourceSummary.ADMIN
                        else ReportSource.USER
                    )
                    rep = ParkingReport(
                        user_id=admin_user.id if rep_src == ReportSource.ADMIN else driver_user.id,
                        parking_id=loc.id,
                        available_spaces=avail,
                        occupied_spaces=occ,
                        source=rep_src,
                        observed_at=obs_time,
                        moderation_status=ModerationStatus.ACCEPTED,
                        notes="DEMO / SIMULATED baseline observation",
                    )
                    db.add(rep)
                    db.add(
                        ParkingEvent(
                            parking_id=loc.id,
                            event_type="DEMO_SEED_INITIALIZED",
                            old_available=None,
                            new_available=avail,
                            created_at=obs_time,
                        )
                    )
                counts["locations_created"] += 1

    if load_osm_data:
        real_verified_file = Path("data/nagpur_verified_real.json")
        if real_verified_file.exists():
            real_payload = json.loads(real_verified_file.read_text(encoding="utf-8"))
            for item in real_payload.get("locations", []):
                osm_id = item.get("osm_id")
                if osm_id and db.query(ParkingLocation).filter(ParkingLocation.osm_id == osm_id).first():
                    continue
                lat = float(item["latitude"])
                lon = float(item["longitude"])
                cap = max(0, int(item.get("capacity", 0)))
                legal = LegalStatus(item.get("legal_status", "PERMITTED"))
                loc = ParkingLocation(
                    name=item["name"][:200],
                    address=item["address"],
                    street_name=item.get("street_name"),
                    area_name=item.get("area_name"),
                    is_side_lane=bool(item.get("is_side_lane", False)),
                    location=ParkingLocation.point_wkt(lat, lon),
                    latitude=lat,
                    longitude=lon,
                    capacity=cap,
                    vehicle_types=item.get("vehicle_types", ["CAR", "TWO_WHEELER"]),
                    legal_status=legal,
                    source=DataSource(item.get("source", "OSM")),
                    verification_method=item.get("verification_method"),
                    osm_id=osm_id,
                    is_active=True,
                    is_demo=False,
                    last_verified_at=now if legal == LegalStatus.PERMITTED else None,
                )
                db.add(loc)
                db.flush()
                db.add(
                    ParkingStatus(
                        parking_id=loc.id,
                        occupied_spaces=0,
                        available_spaces=0,
                        confidence=0.0,
                        source_summary=SourceSummary.ADMIN,
                        updated_at=now,
                        status_label=StatusLabel.UNKNOWN,
                        is_simulated=False,
                    )
                )
                counts["osm_created"] += 1

        osm_file = Path("data/processed/nagpur_osm_parking_processed.json")
        if osm_file.exists():
            geojson = json.loads(osm_file.read_text(encoding="utf-8"))
            for feat in geojson.get("features", []):
                props = feat.get("properties") or {}
                osm_id = props.get("osm_id")
                if osm_id and db.query(ParkingLocation).filter(ParkingLocation.osm_id == osm_id).first():
                    continue
                lat = float(props["latitude"])
                lon = float(props["longitude"])
                cap = max(0, int(props.get("capacity", 0)))
                legal = LegalStatus(props.get("legal_status", "UNVERIFIED"))

                loc = ParkingLocation(
                    name=props["name"][:200],
                    address=props["address"],
                    street_name=props.get("street_name"),
                    area_name=props.get("area_name"),
                    is_side_lane=bool(props.get("is_side_lane", False)),
                    location=ParkingLocation.point_wkt(lat, lon),
                    latitude=lat,
                    longitude=lon,
                    capacity=cap,
                    vehicle_types=props.get("vehicle_types", ["CAR", "TWO_WHEELER"]),
                    legal_status=legal,
                    source=DataSource.OSM,
                    verification_method=props.get(
                        "verification_method",
                        "OpenStreetMap import (pending field verification)",
                    ),
                    osm_id=osm_id,
                    is_active=True,
                    is_demo=False,
                    last_verified_at=None,
                )
                db.add(loc)
                db.flush()
                db.add(
                    ParkingStatus(
                        parking_id=loc.id,
                        occupied_spaces=0,
                        available_spaces=0,
                        confidence=0.0,
                        source_summary=SourceSummary.ADMIN,
                        updated_at=now,
                        status_label=StatusLabel.UNKNOWN,
                        is_simulated=False,
                    )
                )
                counts["osm_created"] += 1

    db.commit()
    return counts
