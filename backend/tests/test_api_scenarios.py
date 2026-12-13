"""API integration tests covering all 10 Nagpur parking test scenarios & RBAC."""

from unittest.mock import AsyncMock, patch


def test_health_and_demo_seed_endpoints(client):
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    listing = client.get("/api/v1/parking")
    assert listing.status_code == 200
    items = listing.json()
    assert len(items) >= 8
    assert any(p["source"] == "OSM" and p["is_demo"] is False for p in items)
    assert any(p["area_name"] == "Sitabuldi" for p in items)
    assert any(p["area_name"] == "Dharampeth" for p in items)
    assert any(p["area_name"] == "Sadar" for p in items)


def test_scenario_available_full_prohibited_unverified_stale_and_vehicle_filter(client):
    # Query recommendations around Sitabuldi for CAR
    rec_car = client.post(
        "/api/v1/recommendations",
        json={
            "origin_lat": 21.1449,
            "origin_lon": 79.0846,
            "radius_m": 4000,
            "vehicle_type": "CAR",
        },
    )
    assert rec_car.status_code == 200
    recs = rec_car.json()["recommendations"]
    names = [r["parking"]["name"] for r in recs]

    # Scenario 3: Prohibited never recommended
    assert not any("No-Parking" in n for n in names)
    # Scenario 2: Full excluded
    assert not any("Currently Full" in n for n in names)
    # Scenario 8: Two-wheeler only excluded for CAR
    assert not any("Two-Wheeler Zone" in n for n in names)
    # Scenario 4: Unverified flagged
    unv = [r for r in recs if r["parking"]["legal_status"] == "UNVERIFIED"]
    assert len(unv) == 1
    assert unv[0]["is_verified_legal"] is False
    # Scenario 5: Stale flagged
    stale = [r for r in recs if r["parking"]["status"]["status_label"] == "STALE"]
    assert len(stale) == 1
    assert any("not recently verified" in w.lower() for w in stale[0]["warnings"])


def test_scenario_no_parking_within_radius(client):
    # Remote point outside Nagpur urban core with small radius
    rec = client.post(
        "/api/v1/recommendations",
        json={"origin_lat": 21.0200, "origin_lon": 79.2500, "radius_m": 500},
    )
    assert rec.status_code == 200
    body = rec.json()
    assert body["recommendations"] == []
    assert "No eligible available parking" in body["message"]


def test_scenario_report_submission_capacity_constraint_and_moderation(client, admin_headers, driver_headers):
    all_parking = client.get("/api/v1/parking").json()
    sitabuldi_bay = next(p for p in all_parking if "Tekdi Side-Lane" in p["name"])
    prohibited_spot = next(p for p in all_parking if p["legal_status"] == "PROHIBITED")

    # Exceeding capacity must fail with 400
    bad_cap = client.post(
        "/api/v1/reports",
        headers=driver_headers,
        json={"parking_id": sitabuldi_bay["id"], "available_spaces": sitabuldi_bay["capacity"] + 5},
    )
    assert bad_cap.status_code == 400

    # Reporting on PROHIBITED zone must fail with 400
    bad_proh = client.post(
        "/api/v1/reports",
        headers=driver_headers,
        json={"parking_id": prohibited_spot["id"], "available_spaces": 0},
    )
    assert bad_proh.status_code == 400

    # Valid driver report updates status immediately
    ok_rep = client.post(
        "/api/v1/reports",
        headers=driver_headers,
        json={"parking_id": sitabuldi_bay["id"], "available_spaces": 3, "notes": "Nearly full"},
    )
    assert ok_rep.status_code == 201
    report_id = ok_rep.json()["report"]["id"]
    assert ok_rep.json()["updated_status"]["available_spaces"] < 14

    # Admin rejects noisy report -> status recomputes back cleanly
    mod = client.post(
        f"/api/v1/reports/{report_id}/moderate",
        headers=admin_headers,
        json={"moderation_status": "REJECTED", "notes": "Outdated observation"},
    )
    assert mod.status_code == 200
    assert mod.json()["updated_status"]["available_spaces"] == 14


def test_rbac_protects_admin_endpoints(client, driver_headers, admin_headers):
    # Unauthenticated & driver calls to admin endpoints must be rejected
    assert client.get("/api/v1/admin/dashboard").status_code == 401
    assert client.get("/api/v1/admin/dashboard", headers=driver_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/parking",
            headers=driver_headers,
            json={
                "name": "Unauthorized Bay",
                "address": "Nagpur",
                "latitude": 21.14,
                "longitude": 79.08,
                "capacity": 10,
            },
        ).status_code
        == 403
    )

    # Admin succeeds
    dash = client.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert dash.status_code == 200
    assert dash.json()["summary"]["total_registered_locations"] >= 8
    assert dash.json()["summary"]["demo_locations"] == 8
    assert dash.json()["summary"]["real_verified_locations"] >= 1


def test_scenario_osrm_unavailable_graceful_fallback(client):
    all_parking = client.get("/api/v1/parking").json()
    target = next(p for p in all_parking if p["legal_status"] == "PERMITTED")

    with patch(
        "backend.app.services.navigation_service.httpx.AsyncClient.get",
        new=AsyncMock(side_effect=RuntimeError("OSRM timeout")),
    ):
        resp = client.get(
            "/api/v1/navigation/route",
            params={
                "origin_lat": 21.1449,
                "origin_lon": 79.0846,
                "parking_id": target["id"],
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["service_available"] is False
    assert body["provider"] == "FALLBACK_STRAIGHT_LINE"
    assert body["geometry"]["type"] == "LineString"
    assert "google_maps" in body["external_links"]


def test_vision_analyze_endpoint_returns_annotated_slots(client):
    import cv2
    import numpy as np
    from ml.vehicle_detection.detector import VehicleDetection

    # Create blank 640x360 JPEG frame
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", frame)
    assert ok

    mock_dets = [VehicleDetection(label="CAR", confidence=0.92, bbox=(45, 130, 175, 305))]
    with patch(
        "backend.app.api.v1.vision._detector.detect_vehicles",
        return_value=mock_dets,
    ):
        resp = client.post(
            "/api/v1/vision/analyze",
            data={"mode": "YOLO"},
            files={"image": ("bay.jpg", buf.tobytes(), "image/jpeg")},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_mapped_slots"] == 4
    assert data["occupied_slots"] == 1
    assert data["available_slots"] == 3
    assert data["annotated_image_data_url"].startswith("data:image/jpeg;base64,")

    # Also test trained PyTorch Slot-CNN mode on blank/asphalt frame -> all 4 FREE
    resp_cnn = client.post(
        "/api/v1/vision/analyze",
        data={"mode": "SLOT_CNN"},
        files={"image": ("bay.jpg", buf.tobytes(), "image/jpeg")},
    )
    assert resp_cnn.status_code == 200
    assert resp_cnn.json()["mode"] == "SLOT_CNN"
    assert resp_cnn.json()["total_mapped_slots"] == 4


def test_driver_can_submit_parking_space_as_unverified(client, driver_headers):
    # Unauthenticated submission must fail
    unauth = client.post(
        "/api/v1/parking/submit",
        json={
            "name": "Unauth Spot",
            "address": "Sitabuldi, Nagpur",
            "latitude": 21.144,
            "longitude": 79.083,
            "capacity": 5,
        },
    )
    assert unauth.status_code == 401

    # Signed-in driver/owner can register a parking space, forced to UNVERIFIED
    ok = client.post(
        "/api/v1/parking/submit",
        headers=driver_headers,
        json={
            "name": "Owner Driveway Bay",
            "address": "Abhyankar Nagar Lane, Nagpur",
            "area_name": "Dharampeth",
            "latitude": 21.138,
            "longitude": 79.062,
            "capacity": 6,
            "initial_available_spaces": 4,
            "vehicle_types": ["CAR", "TWO_WHEELER"],
            "notes": "Private shop compound parking",
        },
    )
    assert ok.status_code == 201
    created = ok.json()
    assert created["legal_status"] == "UNVERIFIED"
    assert created["source"] == "MANUAL"
    assert created["is_demo"] is False
    assert created["status"]["available_spaces"] == 4
