"""Optional Computer Vision Vehicle Detection Pipeline (OpenCV + PyTorch Slot-CNN + YOLO).

Supports three modes:
- SLOT_CNN: Crops each mapped parking slot polygon/bbox and classifies empty vs. occupied
  using our PyTorch SlotOccupancyNet (trained on overhead/CCTV bay crops, 98.78% test acc).
- YOLO: Runs Ultralytics YOLOv8s and matches vehicle bounding boxes against mapped slot polygons.
- HYBRID: Combines Slot-CNN bay classification with YOLO vehicle detection (filtering out
  oversized false-positive detections > 35% of frame area).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
from shapely.geometry import Polygon, box as shapely_box

from ml.vehicle_detection.slot_classifier import PyTorchSlotClassifier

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


def _crop_zone_bgr(image_bgr: np.ndarray, zone: Dict[str, Any]) -> np.ndarray:
    h, w = image_bgr.shape[:2]
    poly = _zone_to_polygon(zone)
    minx, miny, maxx, maxy = poly.bounds
    x1 = max(0, min(w - 1, int(minx)))
    y1 = max(0, min(h - 1, int(miny)))
    x2 = max(x1 + 1, min(w, int(maxx)))
    y2 = max(y1 + 1, min(h, int(maxy)))
    return image_bgr[y1:y2, x1:x2]


def _draw_annotations(
    image_bgr: np.ndarray,
    mapped_zones: Sequence[Dict[str, Any]],
    output: DetectionPipelineOutput,
    show_detections: bool = True,
) -> bytes:
    canvas = image_bgr.copy()
    slot_by_id = {s.slot_id: s for s in output.slot_results}

    for idx, zone in enumerate(mapped_zones):
        slot_id = str(zone.get("slot_id") or f"slot_{idx + 1}")
        slot_res = slot_by_id.get(slot_id)
        is_occ = slot_res.occupied if slot_res else False
        color = (50, 40, 230) if is_occ else (60, 195, 22)  # BGR: Red=Occupied, Green=Free
        tag = f"{slot_id}: {'OCCUPIED' if is_occ else 'FREE'}"

        if "polygon" in zone and zone["polygon"]:
            pts = np.array(zone["polygon"], dtype=np.int32).reshape((-1, 1, 2))
            cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=3)
            tx, ty = int(pts[0][0][0]), max(18, int(pts[0][0][1]) - 6)
        else:
            x1, y1, x2, y2 = [int(v) for v in zone["bbox"]]
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 3)
            tx, ty = x1 + 4, max(18, y1 - 6)

        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        cv2.rectangle(canvas, (tx - 2, ty - th - 4), (tx + tw + 4, ty + 3), color, -1)
        cv2.putText(
            canvas,
            tag,
            (tx, ty),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    if show_detections:
        for det in output.detections:
            x1, y1, x2, y2 = [int(v) for v in det.bbox]
            cv2.rectangle(canvas, (x1, y1), (x2, y2), (240, 160, 30), 2)
            cv2.putText(
                canvas,
                f"{det.label} {det.confidence:.2f}",
                (x1, min(canvas.shape[0] - 8, y2 + 16)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (240, 210, 80),
                1,
                cv2.LINE_AA,
            )

    ok, buf = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok:
        raise ValueError("Failed to encode annotated frame.")
    return buf.tobytes()


class YOLOParkingDetector:
    """Hybrid Parking Detector: PyTorch Slot-Patch CNN + Ultralytics YOLOv8s."""

    def __init__(
        self,
        model_name: str = "yolov8s.pt",
        conf_threshold: float = 0.22,
        imgsz: int = 960,
    ):
        self.model_name = model_name
        self.conf_threshold = conf_threshold
        self.imgsz = imgsz
        self._model = None
        self.slot_cnn = PyTorchSlotClassifier()

    def _load_model(self):
        if self._model is None:
            from ultralytics import YOLO

            self._model = YOLO(self.model_name)
        return self._model

    def detect_vehicles(self, image_bgr: np.ndarray) -> List[VehicleDetection]:
        """Run YOLO inference, keeping valid vehicle classes and filtering giant false boxes."""
        model = self._load_model()
        img_h, img_w = image_bgr.shape[:2]
        img_area = max(1.0, float(img_h * img_w))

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
                box_area = max(0.0, (xyxy[2] - xyxy[0]) * (xyxy[3] - xyxy[1]))
                # Ignore absurd oversized boxes (>35% of frame, e.g. top-down false BUS over whole row)
                if box_area / img_area > 0.35:
                    continue
                detections.append(
                    VehicleDetection(
                        label=VEHICLE_CLASS_MAP[cls_id],
                        confidence=round(conf, 3),
                        bbox=(float(xyxy[0]), float(xyxy[1]), float(xyxy[2]), float(xyxy[3])),
                    )
                )
        return detections

    def analyze_with_slot_cnn(
        self,
        image_bgr: np.ndarray,
        mapped_zones: Sequence[Dict[str, Any]],
    ) -> DetectionPipelineOutput:
        """Crop every mapped parking bay and classify empty vs. occupied via PyTorch Slot-CNN."""
        if not mapped_zones:
            raise ValueError("Mapped parking-space polygons are required.")
        crops = [_crop_zone_bgr(image_bgr, z) for z in mapped_zones]
        preds = self.slot_cnn.predict_crops(crops)

        slot_results: List[SlotOccupancyResult] = []
        occupied_count = 0
        for idx, (zone, (is_occ, prob)) in enumerate(zip(mapped_zones, preds)):
            slot_id = str(zone.get("slot_id") or f"slot_{idx + 1}")
            if is_occ:
                occupied_count += 1
            slot_results.append(
                SlotOccupancyResult(
                    slot_id=slot_id,
                    occupied=is_occ,
                    overlap_ratio=prob,
                    matched_vehicle=f"SLOT_CNN ({prob:.0%})" if is_occ else None,
                )
            )

        total_slots = len(mapped_zones)
        return DetectionPipelineOutput(
            total_mapped_slots=total_slots,
            occupied_spaces=occupied_count,
            available_spaces=max(0, total_slots - occupied_count),
            total_vehicles_detected=occupied_count,
            slot_results=slot_results,
            detections=[],
        )

    def analyze_image(
        self,
        image_bytes: bytes,
        mapped_zones: Sequence[Dict[str, Any]],
        overlap_threshold: float = 0.25,
        mode: str = "SLOT_CNN",
    ) -> DetectionPipelineOutput:
        """Analyze uploaded frame in SLOT_CNN, YOLO, or HYBRID mode."""
        image_bgr = preprocess_parking_image(image_bytes)
        req_mode = mode.upper()

        if req_mode == "SLOT_CNN" and self.slot_cnn.is_available:
            return self.analyze_with_slot_cnn(image_bgr, mapped_zones)

        detections = self.detect_vehicles(image_bgr)
        yolo_out = match_detections_to_slots(
            detections=detections,
            mapped_zones=mapped_zones,
            overlap_threshold=overlap_threshold,
        )
        if req_mode == "YOLO" or not self.slot_cnn.is_available:
            return yolo_out

        # HYBRID: merge Slot-CNN + YOLO slot detections
        cnn_out = self.analyze_with_slot_cnn(image_bgr, mapped_zones)
        merged_slots: List[SlotOccupancyResult] = []
        occupied_count = 0
        for y_slot, c_slot in zip(yolo_out.slot_results, cnn_out.slot_results):
            is_occ = y_slot.occupied or c_slot.occupied
            if is_occ:
                occupied_count += 1
            matched = y_slot.matched_vehicle or c_slot.matched_vehicle
            merged_slots.append(
                SlotOccupancyResult(
                    slot_id=y_slot.slot_id,
                    occupied=is_occ,
                    overlap_ratio=max(y_slot.overlap_ratio, c_slot.overlap_ratio),
                    matched_vehicle=matched if is_occ else None,
                )
            )
        return DetectionPipelineOutput(
            total_mapped_slots=len(mapped_zones),
            occupied_spaces=occupied_count,
            available_spaces=max(0, len(mapped_zones) - occupied_count),
            total_vehicles_detected=max(len(detections), occupied_count),
            slot_results=merged_slots,
            detections=detections,
        )

    def annotate_image(
        self,
        image_bytes: bytes,
        mapped_zones: Sequence[Dict[str, Any]],
        overlap_threshold: float = 0.25,
        mode: str = "SLOT_CNN",
    ) -> Tuple[DetectionPipelineOutput, bytes]:
        """Run detection + draw green/red parking slot polygons onto JPEG bytes."""
        image_bgr = preprocess_parking_image(image_bytes)
        req_mode = mode.upper()

        if req_mode == "SLOT_CNN" and self.slot_cnn.is_available:
            output = self.analyze_with_slot_cnn(image_bgr, mapped_zones)
            jpg = _draw_annotations(image_bgr, mapped_zones, output, show_detections=False)
            return output, jpg

        detections = self.detect_vehicles(image_bgr)
        yolo_out = match_detections_to_slots(
            detections=detections,
            mapped_zones=mapped_zones,
            overlap_threshold=overlap_threshold,
        )
        if req_mode == "YOLO" or not self.slot_cnn.is_available:
            jpg = _draw_annotations(image_bgr, mapped_zones, yolo_out, show_detections=True)
            return yolo_out, jpg

        cnn_out = self.analyze_with_slot_cnn(image_bgr, mapped_zones)
        merged_slots: List[SlotOccupancyResult] = []
        occupied_count = 0
        for y_slot, c_slot in zip(yolo_out.slot_results, cnn_out.slot_results):
            is_occ = y_slot.occupied or c_slot.occupied
            if is_occ:
                occupied_count += 1
            merged_slots.append(
                SlotOccupancyResult(
                    slot_id=y_slot.slot_id,
                    occupied=is_occ,
                    overlap_ratio=max(y_slot.overlap_ratio, c_slot.overlap_ratio),
                    matched_vehicle=(y_slot.matched_vehicle or c_slot.matched_vehicle) if is_occ else None,
                )
            )
        merged_out = DetectionPipelineOutput(
            total_mapped_slots=len(mapped_zones),
            occupied_spaces=occupied_count,
            available_spaces=max(0, len(mapped_zones) - occupied_count),
            total_vehicles_detected=max(len(detections), occupied_count),
            slot_results=merged_slots,
            detections=detections,
        )
        jpg = _draw_annotations(image_bgr, mapped_zones, merged_out, show_detections=True)
        return merged_out, jpg
