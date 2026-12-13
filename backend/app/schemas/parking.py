"""Parking location, status, report, recommendation, and navigation schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


VALID_VEHICLE_TYPES = {"CAR", "TWO_WHEELER"}
VALID_LEGAL_STATUS = {"PERMITTED", "UNVERIFIED", "PROHIBITED"}
VALID_SOURCES = {"OSM", "MANUAL", "ADMIN"}


class ParkingStatusOut(BaseModel):
    occupied_spaces: int
    available_spaces: int
    confidence: float
    source_summary: str
    updated_at: datetime
    status_label: str
    is_simulated: bool

    model_config = {"from_attributes": True}


class ParkingLocationBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    address: str = Field(..., min_length=3, max_length=500)
    street_name: Optional[str] = Field(None, max_length=200)
    area_name: Optional[str] = Field(None, max_length=120)
    is_side_lane: bool = True
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    capacity: int = Field(..., ge=0, le=5000)
    vehicle_types: List[str] = Field(default_factory=lambda: ["CAR", "TWO_WHEELER"])
    legal_status: str = Field(default="UNVERIFIED")
    source: str = Field(default="ADMIN")
    verification_method: Optional[str] = Field(None, max_length=200)
    osm_id: Optional[str] = Field(None, max_length=120)
    is_demo: bool = False
    polygon_zones: Optional[List[Dict[str, Any]]] = None

    @field_validator("vehicle_types")
    @classmethod
    def validate_vehicle_types(cls, v: List[str]) -> List[str]:
        normalized = [item.upper() for item in v]
        for item in normalized:
            if item not in VALID_VEHICLE_TYPES:
                raise ValueError(f"Unsupported vehicle type: {item}")
        return normalized

    @field_validator("legal_status")
    @classmethod
    def validate_legal_status(cls, v: str) -> str:
        val = v.upper()
        if val not in VALID_LEGAL_STATUS:
            raise ValueError(f"Invalid legal_status: {v}")
        return val

    @field_validator("source")
    @classmethod
    def validate_source(cls, v: str) -> str:
        val = v.upper()
        if val not in VALID_SOURCES:
            raise ValueError(f"Invalid source: {v}")
        return val


class ParkingLocationCreate(ParkingLocationBase):
    initial_available_spaces: Optional[int] = Field(None, ge=0)

    @model_validator(mode="after")
    def validate_initial_spaces(self) -> "ParkingLocationCreate":
        if (
            self.initial_available_spaces is not None
            and self.initial_available_spaces > self.capacity
        ):
            raise ValueError("initial_available_spaces cannot exceed capacity")
        return self


class PublicParkingSubmit(BaseModel):
    """Schema for drivers/owners submitting a candidate parking space (always UNVERIFIED)."""

    name: str = Field(..., min_length=2, max_length=200)
    address: str = Field(..., min_length=3, max_length=500)
    street_name: Optional[str] = Field(None, max_length=200)
    area_name: Optional[str] = Field("Sitabuldi", max_length=120)
    is_side_lane: bool = True
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    capacity: int = Field(..., ge=1, le=500)
    initial_available_spaces: Optional[int] = Field(None, ge=0)
    vehicle_types: List[str] = Field(default_factory=lambda: ["CAR", "TWO_WHEELER"])
    notes: Optional[str] = Field(None, max_length=200)

    @field_validator("vehicle_types")
    @classmethod
    def validate_vehicle_types(cls, v: List[str]) -> List[str]:
        normalized = [item.upper() for item in v]
        for item in normalized:
            if item not in VALID_VEHICLE_TYPES:
                raise ValueError(f"Unsupported vehicle type: {item}")
        return normalized or ["CAR", "TWO_WHEELER"]

    @model_validator(mode="after")
    def validate_avail(self) -> "PublicParkingSubmit":
        if (
            self.initial_available_spaces is not None
            and self.initial_available_spaces > self.capacity
        ):
            raise ValueError("initial_available_spaces cannot exceed capacity")
        return self


class ParkingLocationUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    address: Optional[str] = Field(None, min_length=3, max_length=500)
    street_name: Optional[str] = None
    area_name: Optional[str] = None
    is_side_lane: Optional[bool] = None
    capacity: Optional[int] = Field(None, ge=0, le=5000)
    vehicle_types: Optional[List[str]] = None
    legal_status: Optional[str] = None
    verification_method: Optional[str] = None
    is_active: Optional[bool] = None
    available_spaces_override: Optional[int] = Field(None, ge=0)
    polygon_zones: Optional[List[Dict[str, Any]]] = None

    @field_validator("legal_status")
    @classmethod
    def validate_legal_opt(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        val = v.upper()
        if val not in VALID_LEGAL_STATUS:
            raise ValueError(f"Invalid legal_status: {v}")
        return val


class ParkingLocationOut(BaseModel):
    id: UUID
    name: str
    address: str
    street_name: Optional[str]
    area_name: Optional[str]
    is_side_lane: bool
    latitude: float
    longitude: float
    capacity: int
    vehicle_types: List[str]
    legal_status: str
    source: str
    verification_method: Optional[str]
    osm_id: Optional[str]
    is_active: bool
    is_demo: bool
    created_at: datetime
    last_verified_at: Optional[datetime]
    status: Optional[ParkingStatusOut] = None
    distance_meters: Optional[float] = None
    polygon_zones: Optional[List[Dict[str, Any]]] = None


class ParkingEventOut(BaseModel):
    id: UUID
    parking_id: UUID
    event_type: str
    old_available: Optional[int]
    new_available: Optional[int]
    created_at: datetime

    model_config = {"from_attributes": True}


class ReportCreate(BaseModel):
    parking_id: UUID
    available_spaces: int = Field(..., ge=0)
    occupied_spaces: Optional[int] = Field(None, ge=0)
    observed_at: Optional[datetime] = None
    notes: Optional[str] = Field(None, max_length=300)
    reporter_fingerprint: Optional[str] = Field(None, max_length=128)


class ReportOut(BaseModel):
    id: UUID
    user_id: Optional[UUID]
    parking_id: UUID
    available_spaces: int
    occupied_spaces: Optional[int]
    source: str
    observed_at: datetime
    created_at: datetime
    moderation_status: str
    image_path: Optional[str]
    notes: Optional[str]

    model_config = {"from_attributes": True}


class ReportModerationRequest(BaseModel):
    moderation_status: str = Field(..., pattern="^(ACCEPTED|REJECTED)$")
    notes: Optional[str] = Field(None, max_length=300)


class ParkingDetailOut(BaseModel):
    parking: ParkingLocationOut
    recent_reports: List[ReportOut]
    recent_events: List[ParkingEventOut]


class RecommendationRequest(BaseModel):
    origin_lat: float = Field(..., ge=-90.0, le=90.0)
    origin_lon: float = Field(..., ge=-180.0, le=180.0)
    radius_m: float = Field(default=2500.0, gt=0.0, le=20000.0)
    vehicle_type: Optional[str] = Field(default=None)
    exclude_stale: bool = False
    include_unverified: bool = True
    include_demo: bool = True
    limit: int = Field(default=10, ge=1, le=50)

    @field_validator("vehicle_type")
    @classmethod
    def validate_veh(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        val = v.upper()
        if val not in VALID_VEHICLE_TYPES:
            raise ValueError(f"Unsupported vehicle_type: {v}")
        return val


class RecommendationItemOut(BaseModel):
    parking: ParkingLocationOut
    distance_meters: float
    score: float
    distance_score: float
    availability_score: float
    confidence_score: float
    legality_score: float
    is_verified_legal: bool
    warnings: List[str]
    reason: str


class RecommendationResponse(BaseModel):
    origin_lat: float
    origin_lon: float
    radius_m: float
    total_candidates_evaluated: int
    recommendations: List[RecommendationItemOut]
    message: Optional[str] = None


class RouteResponse(BaseModel):
    provider: str  # "OSRM" | "FALLBACK_STRAIGHT_LINE"
    service_available: bool
    origin_lat: float
    origin_lon: float
    dest_lat: float
    dest_lon: float
    distance_meters: float
    duration_seconds: float
    geometry: Dict[str, Any]
    external_links: Dict[str, str]
    warning: Optional[str] = None
