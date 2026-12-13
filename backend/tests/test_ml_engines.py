"""Unit tests for AI/ML Confidence Engine, Recommendation Ranker, and YOLO Slot Matcher."""

from datetime import datetime, timedelta, timezone

import pytest

from ml.availability.confidence import (
    ConfidenceConfig,
    ObservationInput,
    deduplicate_independent_reports,
    evaluate_availability,
)
from ml.recommendation.ranker import CandidateParking, rank_parking_candidates
from ml.vehicle_detection.detector import VehicleDetection, match_detections_to_slots


def test_confidence_decay_and_stale_classification():
    now = datetime.now(timezone.utc)
    cfg = ConfidenceConfig(tau_minutes=90.0, stale_threshold_minutes=180.0)

    fresh = evaluate_availability(
        capacity=20,
        observations=[ObservationInput(12, "ADMIN", now - timedelta(minutes=5), "admin1")],
        now=now,
        config=cfg,
    )
    assert fresh.status_label == "AVAILABLE"
    assert fresh.available_spaces == 12
    assert fresh.confidence > 75.0

    stale = evaluate_availability(
        capacity=20,
        observations=[ObservationInput(12, "USER", now - timedelta(minutes=240), "u1")],
        now=now,
        config=cfg,
    )
    assert stale.status_label == "STALE"
    assert stale.confidence < 15.0


def test_same_reporter_is_not_treated_as_independent():
    now = datetime.now(timezone.utc)
    obs = [
        ObservationInput(10, "USER", now - timedelta(minutes=2), reporter_key="user-42"),
        ObservationInput(10, "USER", now - timedelta(minutes=4), reporter_key="user-42"),
        ObservationInput(10, "USER", now - timedelta(minutes=6), reporter_key="user-42"),
    ]
    deduped = deduplicate_independent_reports(obs)
    assert len(deduped) == 1

    res = evaluate_availability(capacity=20, observations=obs, now=now)
    assert res.independent_report_count == 1


def test_conflicting_reports_lower_agreement_and_confidence():
    now = datetime.now(timezone.utc)
    agreeing = evaluate_availability(
        capacity=20,
        observations=[
            ObservationInput(10, "USER", now - timedelta(minutes=5), "u1"),
            ObservationInput(10, "USER", now - timedelta(minutes=6), "u2"),
        ],
        now=now,
    )
    conflicting = evaluate_availability(
        capacity=20,
        observations=[
            ObservationInput(0, "USER", now - timedelta(minutes=5), "u1"),
            ObservationInput(20, "USER", now - timedelta(minutes=6), "u2"),
        ],
        now=now,
    )
    assert agreeing.agreement_score > conflicting.agreement_score
    assert agreeing.confidence > conflicting.confidence


def test_recommendation_rules_and_vehicle_compatibility():
    origin_lat, origin_lon = 21.1449, 79.0846
    candidates = [
        CandidateParking(
            parking_id="prohibited",
            name="Main Road No Parking",
            latitude=21.1449,
            longitude=79.0846,
            capacity=10,
            available_spaces=10,
            confidence=100.0,
            status_label="AVAILABLE",
            legal_status="PROHIBITED",
            vehicle_types=["CAR", "TWO_WHEELER"],
        ),
        CandidateParking(
            parking_id="full",
            name="Full Side Lane",
            latitude=21.1448,
            longitude=79.0840,
            capacity=15,
            available_spaces=0,
            confidence=90.0,
            status_label="FULL",
            legal_status="PERMITTED",
            vehicle_types=["CAR"],
        ),
        CandidateParking(
            parking_id="two_wheeler_only",
            name="Two-Wheeler Bay",
            latitude=21.1447,
            longitude=79.0835,
            capacity=30,
            available_spaces=18,
            confidence=88.0,
            status_label="AVAILABLE",
            legal_status="PERMITTED",
            vehicle_types=["TWO_WHEELER"],
        ),
        CandidateParking(
            parking_id="unverified_lane",
            name="Unverified Lane",
            latitude=21.1445,
            longitude=79.0832,
            capacity=12,
            available_spaces=8,
            confidence=75.0,
            status_label="AVAILABLE",
            legal_status="UNVERIFIED",
            vehicle_types=["CAR", "TWO_WHEELER"],
        ),
        CandidateParking(
            parking_id="verified_car",
            name="Verified Side Lane",
            latitude=21.1444,
            longitude=79.0825,
            capacity=24,
            available_spaces=14,
            confidence=92.0,
            status_label="AVAILABLE",
            legal_status="PERMITTED",
            vehicle_types=["CAR", "TWO_WHEELER"],
        ),
    ]

    car_ranked = rank_parking_candidates(
        origin_lat, origin_lon, candidates, radius_meters=1500.0, vehicle_type="CAR"
    )
    ids = [r.parking_id for r in car_ranked]
    assert "prohibited" not in ids
    assert "full" not in ids
    assert "two_wheeler_only" not in ids
    assert ids[0] == "verified_car"

    unverified_item = next(r for r in car_ranked if r.parking_id == "unverified_lane")
    assert unverified_item.is_verified_legal is False
    assert len(unverified_item.warnings) > 0


def test_cv_slot_matching_ignores_vehicles_outside_mapped_slots():
    mapped_zones = [
        {"slot_id": "S1", "bbox": [10, 10, 110, 110]},
        {"slot_id": "S2", "bbox": [130, 10, 230, 110]},
        {"slot_id": "S3", "bbox": [250, 10, 350, 110]},
    ]
    detections = [
        # Parked inside S1
        VehicleDetection(label="CAR", confidence=0.91, bbox=(15, 15, 105, 105)),
        # Driving past on main road far outside S1-S3
        VehicleDetection(label="CAR", confidence=0.88, bbox=(10, 300, 150, 420)),
        VehicleDetection(label="TWO_WHEELER", confidence=0.82, bbox=(200, 310, 270, 390)),
    ]
    out = match_detections_to_slots(detections=detections, mapped_zones=mapped_zones)
    assert out.total_mapped_slots == 3
    assert out.total_vehicles_detected == 3
    assert out.occupied_spaces == 1
    assert out.available_spaces == 2

    with pytest.raises(ValueError):
        match_detections_to_slots(detections=detections, mapped_zones=[])
