# ParkSmart AI — System Architecture

## Overview
ParkSmart AI is an intelligent side-lane parking discovery and verification platform designed for Nagpur, Maharashtra (initial corridors: **Sitabuldi**, **Dharampeth**, **Sadar**).

## High-Level Layers
1. **Frontend (`frontend/`)**
   - React 18 + Vite + Tailwind CSS + React Router + Axios + Leaflet / React-Leaflet.
   - Communicates exclusively with `/api/v1/*` REST APIs.
   - Displays color-coded parking status (`AVAILABLE`, `FULL`, `STALE`/`UNKNOWN`, `UNVERIFIED`, `PROHIBITED`) and OpenStreetMap road network with OSRM routes.
2. **Backend (`backend/`)**
   - FastAPI + Pydantic v2 + SQLAlchemy 2.0 + GeoAlchemy2 + Alembic + PyJWT + bcrypt.
   - **RBAC:** Public discovery & driver reporting; Administrator-only verification, location creation, report moderation, CV checks, and analytics.
   - **Data Integrity:** `DEMO / SIMULATED` records are explicitly tagged (`is_demo`, `is_simulated`) and kept distinct from field-verified municipal data.
3. **Database (`PostgreSQL + PostGIS` / Local SQLite Fallback)**
   - Core tables: `users`, `parking_locations`, `parking_status`, `parking_reports`, `parking_searches`, `parking_events`.
   - Spatial indexing via PostGIS `GIST` index on `GEOGRAPHY(Point, 4326)` and database-level capacity constraints.
4. **AI/ML Engines (`ml/`)**
   - **Availability Confidence Engine (`ml/availability/confidence.py`):** Exponential decay $F = e^{-t/\tau}$, source reliability weights (`ADMIN=1.0`, `CV=0.8`, `USER=0.7`), reporter independence deduplication, inter-report agreement scoring, and automatic `STALE` classification.
   - **Recommendation Ranker (`ml/recommendation/ranker.py`):** Configurable scoring $0.30D + 0.30A + 0.25C + 0.15L$ with hard exclusions for `PROHIBITED` and `FULL` locations, vehicle compatibility checks, and explicit warnings for `UNVERIFIED` / `STALE` locations.
   - **Optional Computer Vision (`ml/vehicle_detection/detector.py`):** OpenCV preprocessing + Ultralytics YOLO vehicle detection matched strictly against mapped parking-space polygons (`polygon_zones`).
