"""Optional Computer Vision Vehicle Detection Pipeline (OpenCV + Ultralytics YOLO).

Estimates occupied spaces ONLY by matching detected vehicle bounding boxes against
mapped parking-space polygons/bboxes. Arbitrary vehicles outside mapped bays are ignored.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
from shapely.geometry import Polygon, box as shapely_box

# COCO class IDs relevant to Nagpur parking bays
VEHICLE_CLASS_MAP: Dict[int, str] = {
    2: "CAR",
    3: "TWO_WHEELER",
    5: "BUS",
    7: "TRUCK",
}


@dataclass(frozen=True)
class VehicleDetection:
    """Single detected vehicle bounding box in image pixel coordinates."""

    label: str
    confidence: float
    bbox: Tuple[float, float, float, float]  # x1, y1, x2, y2


@dataclass(frozen=True)
class SlotOccupancyResult:
    """Occupancy state of one mapped parking space polygon."""

    slot_id: str
    occupied: bool
    overlap_ratio: float
    matched_vehicle: Optional[str]


@dataclass(frozen=True)
class DetectionPipelineOutput:
    """Full pipeline result ready for the availability confidence service."""

    total_mapped_slots: int
    occupied_spaces: int
    available_spaces: int
    total_vehicles_detected: int
    slot_results: List[SlotOccupancyResult]
    detections: List[VehicleDetection]


def preprocess_parking_image(image_bytes: bytes, target_max_dim: int = 1280) -> np.ndarray:
    """Decode raw image bytes with OpenCV and apply light contrast normalization."""
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Unable to decode uploaded image.")

    h, w = img.shape[:2]
    max_dim = max(h, w)
    if max_dim > target_max_dim:
        scale = target_max_dim / float(max_dim)
        img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)

    # Mild CLAHE on luminance channel for varied Indian street lighting
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l_chan, a_chan, b_chan = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    l_norm = clahe.apply(l_chan)
    merged = cv2.merge((l_norm, a_chan, b_chan))
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)


def _zone_to_polygon(zone: Dict[str, Any]) -> Polygon:
    if "polygon" in zone and zone["polygon"]:
        return Polygon(zone["polygon"])
    if "bbox" in zone and len(zone["bbox"]) == 4:
        x1, y1, x2, y2 = zone["bbox"]
        return shapely_box(float(x1), float(y1), float(x2), float(y2))
    raise ValueError(f"Mapped zone {zone} must contain 'polygon' or 4-element 'bbox'.")


def match_detections_to_slots(
    detections: Sequence[VehicleDetection],
    mapped_zones: Sequence[Dict[str, Any]],
    overlap_threshold: float = 0.25,
) -> DetectionPipelineOutput:
    """Compare detected vehicle boxes against mapped parking-space polygons."""
    if not mapped_zones:
        raise ValueError(
            "Mapped parking-space polygons are required; raw vehicle counting is disallowed."
        )

    slot_results: List[SlotOccupancyResult] = []
    occupied_count = 0

    for idx, zone in enumerate(mapped_zones):
        slot_id = str(zone.get("slot_id") or f"slot_{idx + 1}")
        slot_poly = _zone_to_polygon(zone)
        slot_area = max(1e-6, slot_poly.area)

        best_overlap = 0.0
        best_label: Optional[str] = None

        for det in detections:
            det_box = shapely_box(*det.bbox)
            inter_area = slot_poly.intersection(det_box).area
            # Measure fraction of the parking slot covered by the vehicle
            overlap_ratio = inter_area / slot_area
            if overlap_ratio > best_overlap:
                best_overlap = overlap_ratio
                best_label = det.label

        is_occ = best_overlap >= overlap_threshold
        if is_occ:
            occupied_count += 1

        slot_results.append(
            SlotOccupancyResult(
                slot_id=slot_id,
                occupied=is_occ,
                overlap_ratio=round(best_overlap, 3),
                matched_vehicle=best_label if is_occ else None,
            )
        )

    total_slots = len(mapped_zones)
    return DetectionPipelineOutput(
        total_mapped_slots=total_slots,
        occupied_spaces=occupied_count,
        available_spaces=max(0, total_slots - occupied_count),
        total_vehicles_detected=len(detections),
        slot_results=slot_results,
        detections=list(detections),
    )


class YOLOParkingDetector:
    """Lazy-loading Ultralytics YOLO detector for parking-space occupancy estimation."""

    def __init__(
        self,
        model_name: str = "yolov8s.pt",
        conf_threshold: float = 0.18,
        imgsz: int = 960,
    ):
        self.model_name = model_name
        self.conf_threshold = conf_threshold
        self.imgsz = imgsz
        self._model = None

    def _load_model(self):
        if self._model is None:
            from ultralytics import YOLO

            self._model = YOLO(self.model_name)
        return self._model

    def detect_vehicles(self, image_bgr: np.ndarray) -> List[VehicleDetection]:
        """Run YOLO inference and keep only vehicle classes."""
        model = self._load_model()
        results = model.predict(
            image_bgr,
            conf=self.conf_threshold,
            imgsz=self.imgsz,
            iou=0.45,
            verbose=False,
        )
        detections: List[VehicleDetection] = []
        for res in results:
            if res.boxes is None:
                continue
            for box_obj in res.boxes:
                cls_id = int(box_obj.cls[0].item())
                if cls_id not in VEHICLE_CLASS_MAP:
                    continue
                xyxy = box_obj.xyxy[0].tolist()
                conf = float(box_obj.conf[0].item())
                detections.append(
                    VehicleDetection(
                        label=VEHICLE_CLASS_MAP[cls_id],
                        confidence=round(conf, 3),
                        bbox=(float(xyxy[0]), float(xyxy[1]), float(xyxy[2]), float(xyxy[3])),
                    )
                )
        return detections

    def analyze_image(
        self,
        image_bytes: bytes,
        mapped_zones: Sequence[Dict[str, Any]],
        overlap_threshold: float = 0.25,
    ) -> DetectionPipelineOutput:
        """Full image -> OpenCV preprocess -> YOLO detection -> polygon slot matching."""
        image_bgr = preprocess_parking_image(image_bytes)
        detections = self.detect_vehicles(image_bgr)
        return match_detections_to_slots(
            detections=detections,
            mapped_zones=mapped_zones,
            overlap_threshold=overlap_threshold,
        )

    def annotate_image(
        self,
        image_bytes: bytes,
        mapped_zones: Sequence[Dict[str, Any]],
        overlap_threshold: float = 0.25,
    ) -> Tuple[DetectionPipelineOutput, bytes]:
        """Run detection + draw green/red parking slot polygons and vehicle boxes onto JPEG bytes."""
        image_bgr = preprocess_parking_image(image_bytes)
        detections = self.detect_vehicles(image_bgr)
        output = match_detections_to_slots(
            detections=detections,
            mapped_zones=mapped_zones,
            overlap_threshold=overlap_threshold,
        )

        canvas = image_bgr.copy()
        slot_by_id = {s.slot_id: s for s in output.slot_results}

        for idx, zone in enumerate(mapped_zones):
            slot_id = str(zone.get("slot_id") or f"slot_{idx + 1}")
            slot_res = slot_by_id.get(slot_id)
            is_occ = slot_res.occupied if slot_res else False
            color = (60, 40, 225) if is_occ else (80, 185, 16)  # BGR: Red=Occupied, Green=Free
            status_txt = f"{slot_id}: {'OCCUPIED' if is_occ else 'FREE'}"

            if "polygon" in zone and zone["polygon"]:
                pts = np.array(zone["polygon"], dtype=np.int32).reshape((-1, 1, 2))
                cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=3)
                tx, ty = int(pts[0][0][0]), max(20, int(pts[0][0][1]) - 8)
            else:
                x1, y1, x2, y2 = [int(v) for v in zone["bbox"]]
                cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 3)
                tx, ty = x1 + 4, max(20, y1 - 8)

            cv2.putText(
                canvas,
                status_txt,
                (tx, ty),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                color,
                2,
                cv2.LINE_AA,
            )

        for det in detections:
            x1, y1, x2, y2 = [int(v) for v in det.bbox]
            cv2.rectangle(canvas, (x1, y1), (x2, y2), (240, 160, 30), 2)
            cv2.putText(
                canvas,
                f"{det.label} {det.confidence:.2f}",
                (x1, min(canvas.shape[0] - 8, y2 + 18)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (240, 200, 60),
                2,
                cv2.LINE_AA,
            )

        ok, buf = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
        if not ok:
            raise ValueError("Failed to encode annotated frame.")
        return output, buf.tobytes()
