# ParkSmart AI — Discover Parking. Avoid Congestion.

Intelligent Side-Lane Parking Discovery & Recommendation Platform for **Nagpur, Maharashtra, India** (initial corridors: **Sitabuldi**, **Dharampeth**, **Sadar**).

## Tech Stack
- **Frontend:** React, Vite, Tailwind CSS, React Router, Axios, Leaflet, React-Leaflet, Lucide React
- **Backend:** Python, FastAPI, SQLAlchemy, GeoAlchemy2, Alembic, Pydantic, PyJWT, bcrypt
- **Database:** PostgreSQL + PostGIS (`GEOGRAPHY(Point, 4326)`, GIST spatial indexes, capacity triggers) with automatic SQLite fallback for local development
- **AI/ML:** Time-decay Confidence Engine, Multi-factor Recommendation Ranker, Optional Ultralytics YOLO + OpenCV polygon-slot detector
- **Mapping & Routing:** OpenStreetMap + OSRM Routing API (with resilient fallback)

## Repository Layout
```
frontend/   React + Vite + Leaflet UI
backend/    FastAPI app, Alembic migrations, services, and pytest suite
ml/         Confidence engine, recommendation ranker, YOLO detector, experiments
data/       Sample DEMO Nagpur dataset & OSM Overpass raw/processed folders
docs/       Architecture, API reference, and hackathon demo script
```

## Quick Start (Local Development)

### 1. Backend
```bash
cp .env.example .env
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --port 8000
```
API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
App URL: `http://localhost:5173`

### 3. PostgreSQL + PostGIS with Docker
```bash
docker compose up --build
```
Run Alembic migrations against PostgreSQL + PostGIS:
```bash
alembic upgrade head
```

### 4. Run Tests
```bash
pytest -v
```

## Data Integrity & Attribution
- All sample records in `data/sample_parking.json` are explicitly labeled `DEMO / SIMULATED` and must not be represented as live municipal telemetry.
- Unverified locations are labeled `UNVERIFIED` and never presented as confirmed legal parking.
- Map tiles & road data: © OpenStreetMap contributors (ODbL).
