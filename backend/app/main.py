"""ParkSmart AI FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.v1 import api_v1_router
from backend.app.core.config import get_settings
from backend.app.db.seed import seed_database
from backend.app.db.session import SessionLocal, init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema and seed baseline demo data when empty."""
    init_db()
    db = SessionLocal()
    try:
        seed_database(db, load_demo_data=True)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ParkSmart AI API",
        description=(
            "Intelligent Side-Lane Parking Discovery & Recommendation Platform "
            "for Nagpur, Maharashtra, India."
        ),
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ValueError)
    async def value_error_handler(_request: Request, exc: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    app.include_router(api_v1_router)

    @app.get("/", tags=["Root"])
    def root():
        return {
            "service": "ParkSmart AI",
            "tagline": "Discover Parking. Avoid Congestion.",
            "docs": "/docs",
            "health": "/api/v1/health",
        }

    return app


app = create_app()
