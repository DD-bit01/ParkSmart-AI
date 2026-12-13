# ParkSmart AI — API Documentation

Base URL: `/api/v1` (Interactive Swagger UI available at `/docs`).

## Health
- `GET /api/v1/health` — Returns service status, database connectivity, and active dialect.

## Authentication
- `POST /api/v1/auth/register` — Register a `DRIVER` account.
- `POST /api/v1/auth/login` — Authenticate and receive JWT bearer token.
- `GET /api/v1/auth/me` — Return current authenticated user.

## Parking Discovery
- `GET /api/v1/parking` — List active parking locations (`area_name`, `vehicle_type`, `legal_status`, `include_demo`).
- `GET /api/v1/parking/nearby` — Radius search (`lat`, `lon`, `radius_m`, `vehicle_type`, `sort_by=distance|available|confidence`).
- `GET /api/v1/parking/{parking_id}` — Detailed parking metadata, status, recent reports, and audit events.
- `GET /api/v1/parking/{parking_id}/status` — Current availability & confidence state.
- `POST /api/v1/parking` *(ADMIN)* — Register a new parking location.
- `PATCH /api/v1/parking/{parking_id}` *(ADMIN)* — Update details, verify legal status, or override occupancy.

## Availability Reports & CV
- `POST /api/v1/reports` — Submit an availability observation (`available_spaces <= capacity`).
- `GET /api/v1/reports/{parking_id}` — View reports for a parking location.
- `POST /api/v1/reports/{report_id}/moderate` *(ADMIN)* — Accept or reject a report and recompute confidence/status.
- `POST /api/v1/reports/{parking_id}/cv-detect` *(ADMIN)* — Upload an image to run YOLO + OpenCV polygon-slot occupancy detection.

## Recommendations & Navigation
- `POST /api/v1/recommendations` — Rank nearby legal, available parking options using the AI recommendation engine.
- `GET /api/v1/navigation/route` — Compute OSRM driving route (`origin_lat`, `origin_lon`, `parking_id`) with straight-line fallback and external navigation deep-links.

## Admin & Analytics
- `GET /api/v1/admin/dashboard` *(ADMIN)* — Utilization metrics, real vs. demo breakdown, area breakdown, and controlled simulation comparison.
- `GET /api/v1/admin/parking` *(ADMIN)* — List all parking locations.
- `POST /api/v1/admin/parking` *(ADMIN)* — Register parking.
- `PATCH /api/v1/admin/parking/{parking_id}` *(ADMIN)* — Update/verify parking.
- `GET /api/v1/admin/reports` *(ADMIN)* — List moderation queue.
- `POST /api/v1/admin/import-osm` *(ADMIN)* — Trigger Nagpur Overpass OSM import as `UNVERIFIED`.
