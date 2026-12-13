"""API v1 router aggregator."""

from fastapi import APIRouter

from backend.app.api.v1 import admin, auth, health, navigation, parking, recommendations, reports, vision

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(parking.router)
api_v1_router.include_router(reports.router)
api_v1_router.include_router(recommendations.router)
api_v1_router.include_router(navigation.router)
api_v1_router.include_router(admin.router)
api_v1_router.include_router(vision.router)
