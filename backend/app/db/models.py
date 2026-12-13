"""ORM models matching the ParkSmart AI PostgreSQL + PostGIS schema."""

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship, validates

from backend.app.db.base import Base
from backend.app.db.types import GUID, GeographyPoint, JSONDict, StringArray


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserRole(str, enum.Enum):
    DRIVER = "DRIVER"
    ADMIN = "ADMIN"


class LegalStatus(str, enum.Enum):
    PERMITTED = "PERMITTED"
    UNVERIFIED = "UNVERIFIED"
    PROHIBITED = "PROHIBITED"


class DataSource(str, enum.Enum):
    OSM = "OSM"
    MANUAL = "MANUAL"
    ADMIN = "ADMIN"


class SourceSummary(str, enum.Enum):
    USER = "USER"
    ADMIN = "ADMIN"
    CV = "CV"
    HYBRID = "HYBRID"


class StatusLabel(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    FULL = "FULL"
    STALE = "STALE"
    UNKNOWN = "UNKNOWN"


class ReportSource(str, enum.Enum):
    USER = "USER"
    ADMIN = "ADMIN"
    CV = "CV"


class ModerationStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"


class SearchOutcome(str, enum.Enum):
    FOUND = "FOUND"
    NOT_FOUND = "NOT_FOUND"
    UNKNOWN = "UNKNOWN"


class User(Base):
    __tablename__ = "users"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    name = Column(String(120), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(Enum(UserRole, name="user_role"), nullable=False, default=UserRole.DRIVER)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    reports = relationship("ParkingReport", back_populates="user")
    searches = relationship("ParkingSearch", back_populates="user")


class ParkingLocation(Base):
    __tablename__ = "parking_locations"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    name = Column(String(200), nullable=False)
    address = Column(Text, nullable=False)
    street_name = Column(String(200), nullable=True)
    area_name = Column(String(120), nullable=True, index=True)
    is_side_lane = Column(Boolean, nullable=False, default=True)

    # Spatial point in SRID 4326 plus explicit coordinates for cross-dialect accuracy
    location = Column(GeographyPoint(), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)

    capacity = Column(Integer, nullable=False)
    vehicle_types = Column(StringArray(), nullable=False, default=lambda: ["CAR", "TWO_WHEELER"])
    legal_status = Column(
        Enum(LegalStatus, name="legal_status"),
        nullable=False,
        default=LegalStatus.UNVERIFIED,
    )
    source = Column(Enum(DataSource, name="data_source"), nullable=False, default=DataSource.MANUAL)
    verification_method = Column(String(200), nullable=True)
    osm_id = Column(String(120), nullable=True, unique=True)
    is_active = Column(Boolean, nullable=False, default=True)
    is_demo = Column(Boolean, nullable=False, default=False)
    polygon_zones = Column(JSONDict(), nullable=True)

    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_verified_at = Column(DateTime(timezone=True), nullable=True)

    status = relationship(
        "ParkingStatus",
        back_populates="parking",
        uselist=False,
        cascade="all, delete-orphan",
    )
    reports = relationship(
        "ParkingReport",
        back_populates="parking",
        cascade="all, delete-orphan",
    )
    events = relationship(
        "ParkingEvent",
        back_populates="parking",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint("capacity >= 0", name="ck_parking_capacity_non_negative"),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_parking_lat_range"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_parking_lon_range"),
        Index("ix_parking_locations_legal_active", "legal_status", "is_active"),
        Index("ix_parking_locations_lat_lon", "latitude", "longitude"),
    )

    @validates("capacity")
    def validate_capacity(self, _key: str, value: int) -> int:
        if value < 0:
            raise ValueError("capacity cannot be negative")
        return value

    @staticmethod
    def point_wkt(lat: float, lon: float) -> str:
        return f"SRID=4326;POINT({lon} {lat})"


class ParkingStatus(Base):
    __tablename__ = "parking_status"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    parking_id = Column(
        GUID(),
        ForeignKey("parking_locations.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    occupied_spaces = Column(Integer, nullable=False, default=0)
    available_spaces = Column(Integer, nullable=False, default=0)
    confidence = Column(Float, nullable=False, default=0.0)
    source_summary = Column(
        Enum(SourceSummary, name="source_summary"),
        nullable=False,
        default=SourceSummary.USER,
    )
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    status_label = Column(
        Enum(StatusLabel, name="status_label"),
        nullable=False,
        default=StatusLabel.UNKNOWN,
    )
    is_simulated = Column(Boolean, nullable=False, default=False)

    parking = relationship("ParkingLocation", back_populates="status")

    __table_args__ = (
        UniqueConstraint("parking_id", name="uq_parking_status_parking_id"),
        CheckConstraint("occupied_spaces >= 0", name="ck_status_occupied_non_negative"),
        CheckConstraint("available_spaces >= 0", name="ck_status_available_non_negative"),
        CheckConstraint("confidence >= 0 AND confidence <= 100", name="ck_status_confidence_range"),
    )


class ParkingReport(Base):
    __tablename__ = "parking_reports"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        GUID(),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    parking_id = Column(
        GUID(),
        ForeignKey("parking_locations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    available_spaces = Column(Integer, nullable=False)
    occupied_spaces = Column(Integer, nullable=True)
    source = Column(
        Enum(ReportSource, name="report_source"),
        nullable=False,
        default=ReportSource.USER,
    )
    observed_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    moderation_status = Column(
        Enum(ModerationStatus, name="moderation_status"),
        nullable=False,
        default=ModerationStatus.PENDING,
        index=True,
    )
    image_path = Column(Text, nullable=True)
    reporter_fingerprint = Column(String(128), nullable=True)
    notes = Column(Text, nullable=True)

    user = relationship("User", back_populates="reports")
    parking = relationship("ParkingLocation", back_populates="reports")

    __table_args__ = (
        CheckConstraint("available_spaces >= 0", name="ck_report_available_non_negative"),
        CheckConstraint(
            "occupied_spaces IS NULL OR occupied_spaces >= 0",
            name="ck_report_occupied_non_negative",
        ),
        Index("ix_parking_reports_parking_obs", "parking_id", "observed_at"),
    )


class ParkingSearch(Base):
    __tablename__ = "parking_searches"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id = Column(
        GUID(),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    origin = Column(GeographyPoint(), nullable=False)
    origin_lat = Column(Float, nullable=False)
    origin_lon = Column(Float, nullable=False)
    destination = Column(GeographyPoint(), nullable=True)
    destination_lat = Column(Float, nullable=True)
    destination_lon = Column(Float, nullable=True)
    selected_parking_id = Column(
        GUID(),
        ForeignKey("parking_locations.id", ondelete="SET NULL"),
        nullable=True,
    )
    search_radius = Column(Integer, nullable=False, default=1500)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    outcome = Column(
        Enum(SearchOutcome, name="search_outcome"),
        nullable=False,
        default=SearchOutcome.UNKNOWN,
    )
    search_duration_ms = Column(Float, nullable=True)

    user = relationship("User", back_populates="searches")

    __table_args__ = (
        CheckConstraint("search_radius > 0", name="ck_search_radius_positive"),
    )


class ParkingEvent(Base):
    __tablename__ = "parking_events"

    id = Column(GUID(), primary_key=True, default=uuid.uuid4)
    parking_id = Column(
        GUID(),
        ForeignKey("parking_locations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type = Column(String(64), nullable=False)
    old_available = Column(Integer, nullable=True)
    new_available = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    parking = relationship("ParkingLocation", back_populates="events")
