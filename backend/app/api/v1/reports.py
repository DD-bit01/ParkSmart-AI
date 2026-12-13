"""Parking availability reports, moderation, and optional YOLO CV observation routes."""

from pathlib import Path
from typing import List, Optional
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_optional_user, require_admin
from backend.app.db.models import ParkingLocation, ParkingReport, ReportSource, User
from backend.app.db.session import get_db
from backend.app.schemas.parking import (
    ParkingStatusOut,
    ReportCreate,
    ReportModerationRequest,
    ReportOut,
)
from backend.app.services.parking_service import (
    moderate_report,
    submit_availability_report,
    to_parking_out,
)
from ml.vehicle_detection.detector import YOLOParkingDetector

router = APIRouter(prefix="/reports", tags=["Reports"])
_cv_detector = YOLOParkingDetector()


@router.post("", status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """Submit a live parking availability observation (driver or admin)."""
    if not payload.reporter_fingerprint and current_user is None:
        client_host = request.client.host if request.client else "anonymous"
        payload.reporter_fingerprint = f"ip:{client_host}"

    report, _ = submit_availability_report(db=db, payload=payload, user=current_user)
    loc = db.query(ParkingLocation).filter(ParkingLocation.id == report.parking_id).first()
    parking_out = to_parking_out(loc) if loc else None
    return {
        "report": ReportOut.model_validate(report),
        "updated_status": parking_out.status if parking_out else None,
    }


@router.get("/{parking_id}", response_model=List[ReportOut])
def list_reports_for_parking(parking_id: UUID, db: Session = Depends(get_db)):
    """List availability reports for a specific parking location."""
    loc = db.query(ParkingLocation).filter(ParkingLocation.id == parking_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Parking location not found.")

    reports = (
        db.query(ParkingReport)
        .filter(ParkingReport.parking_id == parking_id)
        .order_by(ParkingReport.observed_at.desc())
        .limit(50)
        .all()
    )
    return [ReportOut.model_validate(r) for r in reports]


@router.post("/{report_id}/moderate")
def moderate_parking_report(
    report_id: UUID,
    payload: ReportModerationRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Approve or reject a user report and recompute parking status (ADMIN only)."""
    report, updated_status = moderate_report(
        db=db,
        report_id=report_id,
        moderation_status=payload.moderation_status,
        notes=payload.notes,
    )
    return {
        "report": ReportOut.model_validate(report),
        "updated_status": ParkingStatusOut.model_validate(updated_status),
    }


@router.post("/{parking_id}/cv-detect")
async def detect_parking_occupancy_from_image(
    parking_id: UUID,
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """Optional YOLO + OpenCV vehicle detection matched against mapped parking-space polygons."""
    loc = db.query(ParkingLocation).filter(ParkingLocation.id == parking_id).first()
    if not loc:
        raise HTTPException(status_code=404, detail="Parking location not found.")

    if not loc.polygon_zones:
        raise HTTPException(
            status_code=400,
            detail=(
                "This parking location has no mapped parking-space polygons (`polygon_zones`). "
                "CV occupancy detection requires mapped slot boundaries."
            ),
        )

    raw_bytes = await image.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")

    try:
        cv_result = _cv_detector.analyze_image(
            image_bytes=raw_bytes,
            mapped_zones=loc.polygon_zones,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    uploads_dir = Path("data/raw/cv_uploads")
    uploads_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{parking_id}_{uuid4().hex[:8]}.jpg"
    saved_path = uploads_dir / safe_name
    saved_path.write_bytes(raw_bytes)

    # Bound estimated availability by parking capacity
    est_avail = min(loc.capacity, cv_result.available_spaces)
    est_occ = max(0, loc.capacity - est_avail)

    report_payload = ReportCreate(
        parking_id=loc.id,
        available_spaces=est_avail,
        occupied_spaces=est_occ,
        notes=(
            f"YOLO CV matched {cv_result.occupied_spaces}/{cv_result.total_mapped_slots} "
            f"mapped slots ({cv_result.total_vehicles_detected} total vehicles in frame)"
        ),
    )
    report, _ = submit_availability_report(
        db=db,
        payload=report_payload,
        user=admin_user,
        source_override=ReportSource.CV,
        image_path=str(saved_path),
    )
    updated_loc = db.query(ParkingLocation).filter(ParkingLocation.id == loc.id).first()
    return {
        "cv_summary": {
            "total_mapped_slots": cv_result.total_mapped_slots,
            "occupied_slots": cv_result.occupied_spaces,
            "available_slots": cv_result.available_spaces,
            "total_vehicles_detected": cv_result.total_vehicles_detected,
            "slots": [s.__dict__ for s in cv_result.slot_results],
        },
        "report": ReportOut.model_validate(report),
        "updated_status": to_parking_out(updated_loc).status if updated_loc else None,
    }
