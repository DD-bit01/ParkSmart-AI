"""Application settings loaded from environment variables."""

from functools import lru_cache
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for ParkSmart AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ParkSmart AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Database: PostgreSQL + PostGIS in production; SQLite local fallback when Docker/PG absent
    DATABASE_URL: str = "sqlite:///./parksmart_dev.db"

    # Security
    SECRET_KEY: str = "parksmart-dev-only-secret-key-change-in-production-2027"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # External APIs
    OSRM_BASE_URL: str = "https://router.project-osrm.org"
    OVERPASS_URL: str = "https://overpass-api.de/api/interpreter"

    # Nagpur defaults (map initialization fallback ONLY — never a parking location)
    NAGPUR_CENTER_LAT: float = 21.1458
    NAGPUR_CENTER_LON: float = 79.0882

    # Confidence & Staleness Engine parameters
    CONFIDENCE_TAU_MINUTES: float = 90.0
    STALE_THRESHOLD_MINUTES: float = 180.0

    # Intelligent Recommendation Weights (sum = 1.0)
    REC_WEIGHT_DISTANCE: float = 0.30
    REC_WEIGHT_AVAILABILITY: float = 0.30
    REC_WEIGHT_CONFIDENCE: float = 0.25
    REC_WEIGHT_LEGALITY: float = 0.15

    # Demo admin seed (used only by explicit seed/init helper)
    ADMIN_SEED_EMAIL: str = "admin@parksmart-nagpur.org"
    ADMIN_SEED_PASSWORD: str = "ChangeMeDemoAdmin!2027"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.lower().startswith("postgresql")

    @field_validator("CONFIDENCE_TAU_MINUTES", "STALE_THRESHOLD_MINUTES")
    @classmethod
    def must_be_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Time constants must be positive.")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
