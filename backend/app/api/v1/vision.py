"""Read-only YOLO + OpenCV Camera / Image Parking Slot Inspection API."""

import base64
import json
from typing import Optional
from uuid import UUID

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.app.db.models import ParkingLocation
from backend.app.db.session import get_db
from ml.vehicle_detection.detector import YOLOParkingDetector

router = APIRouter(prefix="/vision", tags=["AI Vision"])
_detector = YOLOParkingDetector()


def _default_zones_for_image(image_bytes: bytes):
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Invalid image file.")
    h, w = img.shape[:2]
    # Scale to match preprocess max dim
    max_dim = max(h, w)
    if max_dim > 1280:
        scale = 1280.0 / max_dim
        w, h = int(w * scale), int(h * scale)

    # 4 equal side-lane parking bays across the lower-middle strip of the camera view
    y1 = int(h * 0.35)
    y2 = int(h * 0.88)
    margin = int(w * 0.06)
    usable_w = w - 2 * margin
    bay_w = usable_w // 4
    gap = int(bay_w * 0.08)
    zones = []
    for i in range(4):
        x1 = margin + i * bay_w + gap // 2
        x2 = margin + (i + 1) * bay_w - gap // 2
        zones.append({"slot_id": f"Bay-{i + 1}", "bbox": [x1, y1, x2, y2]})
    return zones


@router.post("/analyze")
async def analyze_camera_frame(
    image: UploadFile = File(...),
    parking_id: Optional[UUID] = Form(None),
    zones_json: Optional[str] = Form(None),
    mode: str = Form("SLOT_CNN"),
    db: Session = Depends(get_db),
):
    """Run PyTorch Slot-CNN / YOLOv8s + OpenCV on a frame and return annotated occupancy."""
    raw_bytes = await image.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty image upload.")

    mapped_zones = None
    if zones_json:
        try:
            mapped_zones = json.loads(zones_json)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid zones_json format.")
    elif parking_id is not None:
        loc = db.query(ParkingLocation).filter(ParkingLocation.id == parking_id).first()
        if loc and loc.polygon_zones:
            mapped_zones = loc.polygon_zones

    if not mapped_zones:
        mapped_zones = _default_zones_for_image(raw_bytes)

    try:
        result, annotated_jpg = _detector.annotate_image(
            image_bytes=raw_bytes,
            mapped_zones=mapped_zones,
            mode=mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    b64_img = base64.b64encode(annotated_jpg).decode("ascii")
    return {
        "mode": mode.upper(),
        "total_mapped_slots": result.total_mapped_slots,
        "occupied_slots": result.occupied_spaces,
        "available_slots": result.available_spaces,
        "total_vehicles_detected": result.total_vehicles_detected,
        "slots": [s.__dict__ for s in result.slot_results],
        "detections": [
            {"label": d.label, "confidence": d.confidence, "bbox": list(d.bbox)}
            for d in result.detections
        ],
        "annotated_image_data_url": f"data:image/jpeg;base64,{b64_img}",
    }
