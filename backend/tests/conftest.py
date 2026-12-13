"""Pytest fixtures providing isolated test SQLite database and FastAPI TestClient."""

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated test DB before importing app modules
_tmp_dir = tempfile.mkdtemp(prefix="parksmart_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir) / 'test_parksmart.db'}"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-32plus-bytes"

from backend.app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()

from backend.app.db.base import Base  # noqa: E402
from backend.app.db.seed import seed_database  # noqa: E402
from backend.app.db.session import SessionLocal, engine  # noqa: E402
from backend.app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def reset_database():
    """Recreate schema and seed fresh baseline data before each test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db, load_demo_data=True)
    finally:
        db.close()
    yield


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def admin_headers(client):
    settings = get_settings()
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_SEED_EMAIL, "password": settings.ADMIN_SEED_PASSWORD},
    )
    assert resp.status_code == 200
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def driver_headers(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={"name": "Test Driver", "email": "testdriver@example.com", "password": "DriverPass!123"},
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
