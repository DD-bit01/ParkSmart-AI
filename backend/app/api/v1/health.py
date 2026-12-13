"""Health check endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.session import get_db

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Verify API and database connectivity."""
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "service": settings.APP_NAME,
        "database_connected": db_ok,
        "database_dialect": "postgresql+postgis" if settings.is_postgres else "sqlite",
        "city_scope": "Nagpur, Maharashtra, India",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
