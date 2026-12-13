"""Initial ParkSmart AI schema with PostGIS spatial indexes and capacity triggers.

Revision ID: 0001_initial_postgis
Revises:
Create Date: 2026-12-13
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from backend.app.db.types import GUID, GeographyPoint, JSONDict, StringArray

revision: str = "0001_initial_postgis"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "users",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.Enum("DRIVER", "ADMIN", name="user_role"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "parking_locations",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("street_name", sa.String(length=200), nullable=True),
        sa.Column("area_name", sa.String(length=120), nullable=True),
        sa.Column("is_side_lane", sa.Boolean(), nullable=False, server_default=sa.text("true" if is_pg else "1")),
        sa.Column("location", GeographyPoint(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("vehicle_types", StringArray(), nullable=False),
        sa.Column("legal_status", sa.Enum("PERMITTED", "UNVERIFIED", "PROHIBITED", name="legal_status"), nullable=False),
        sa.Column("source", sa.Enum("OSM", "MANUAL", "ADMIN", name="data_source"), nullable=False),
        sa.Column("verification_method", sa.String(length=200), nullable=True),
        sa.Column("osm_id", sa.String(length=120), nullable=True, unique=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true" if is_pg else "1")),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false" if is_pg else "0")),
        sa.Column("polygon_zones", JSONDict(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("capacity >= 0", name="ck_parking_capacity_non_negative"),
        sa.CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_parking_lat_range"),
        sa.CheckConstraint("longitude BETWEEN -180 AND 180", name="ck_parking_lon_range"),
    )
    op.create_index("ix_parking_locations_area_name", "parking_locations", ["area_name"])
    op.create_index("ix_parking_locations_legal_active", "parking_locations", ["legal_status", "is_active"])
    op.create_index("ix_parking_locations_lat_lon", "parking_locations", ["latitude", "longitude"])

    op.create_table(
        "parking_status",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("parking_id", GUID(), sa.ForeignKey("parking_locations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("occupied_spaces", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("available_spaces", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("source_summary", sa.Enum("USER", "ADMIN", "CV", "HYBRID", name="source_summary"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status_label", sa.Enum("AVAILABLE", "FULL", "STALE", "UNKNOWN", name="status_label"), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("false" if is_pg else "0")),
        sa.CheckConstraint("occupied_spaces >= 0", name="ck_status_occupied_non_negative"),
        sa.CheckConstraint("available_spaces >= 0", name="ck_status_available_non_negative"),
        sa.CheckConstraint("confidence >= 0 AND confidence <= 100", name="ck_status_confidence_range"),
    )

    op.create_table(
        "parking_reports",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("parking_id", GUID(), sa.ForeignKey("parking_locations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("available_spaces", sa.Integer(), nullable=False),
        sa.Column("occupied_spaces", sa.Integer(), nullable=True),
        sa.Column("source", sa.Enum("USER", "ADMIN", "CV", name="report_source"), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("moderation_status", sa.Enum("PENDING", "ACCEPTED", "REJECTED", name="moderation_status"), nullable=False),
        sa.Column("image_path", sa.Text(), nullable=True),
        sa.Column("reporter_fingerprint", sa.String(length=128), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint("available_spaces >= 0", name="ck_report_available_non_negative"),
        sa.CheckConstraint("occupied_spaces IS NULL OR occupied_spaces >= 0", name="ck_report_occupied_non_negative"),
    )
    op.create_index("ix_parking_reports_parking_id", "parking_reports", ["parking_id"])
    op.create_index("ix_parking_reports_moderation_status", "parking_reports", ["moderation_status"])
    op.create_index("ix_parking_reports_parking_obs", "parking_reports", ["parking_id", "observed_at"])

    op.create_table(
        "parking_searches",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("origin", GeographyPoint(), nullable=False),
        sa.Column("origin_lat", sa.Float(), nullable=False),
        sa.Column("origin_lon", sa.Float(), nullable=False),
        sa.Column("destination", GeographyPoint(), nullable=True),
        sa.Column("destination_lat", sa.Float(), nullable=True),
        sa.Column("destination_lon", sa.Float(), nullable=True),
        sa.Column("selected_parking_id", GUID(), sa.ForeignKey("parking_locations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("search_radius", sa.Integer(), nullable=False, server_default="1500"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.Enum("FOUND", "NOT_FOUND", "UNKNOWN", name="search_outcome"), nullable=False),
        sa.Column("search_duration_ms", sa.Float(), nullable=True),
        sa.CheckConstraint("search_radius > 0", name="ck_search_radius_positive"),
    )

    op.create_table(
        "parking_events",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("parking_id", GUID(), sa.ForeignKey("parking_locations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("old_available", sa.Integer(), nullable=True),
        sa.Column("new_available", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_parking_events_parking_id", "parking_events", ["parking_id"])

    if is_pg:
        op.execute(
            "CREATE INDEX ix_parking_locations_location_gist "
            "ON parking_locations USING GIST (location)"
        )
        op.execute(
            "CREATE INDEX ix_parking_searches_origin_gist "
            "ON parking_searches USING GIST (origin)"
        )
        # Trigger enforcing available_spaces <= capacity and occupied_spaces <= capacity
        op.execute(
            """
            CREATE OR REPLACE FUNCTION check_parking_status_capacity()
            RETURNS TRIGGER AS $$
            DECLARE
                loc_cap INTEGER;
            BEGIN
                SELECT capacity INTO loc_cap FROM parking_locations WHERE id = NEW.parking_id;
                IF loc_cap IS NOT NULL AND (NEW.available_spaces > loc_cap OR NEW.occupied_spaces > loc_cap) THEN
                    RAISE EXCEPTION 'available_spaces (%) or occupied_spaces (%) cannot exceed capacity (%)',
                        NEW.available_spaces, NEW.occupied_spaces, loc_cap;
                END IF;
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;

            CREATE TRIGGER trg_check_parking_status_capacity
            BEFORE INSERT OR UPDATE ON parking_status
            FOR EACH ROW EXECUTE FUNCTION check_parking_status_capacity();
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_check_parking_status_capacity ON parking_status")
        op.execute("DROP FUNCTION IF EXISTS check_parking_status_capacity()")
        op.execute("DROP INDEX IF EXISTS ix_parking_searches_origin_gist")
        op.execute("DROP INDEX IF EXISTS ix_parking_locations_location_gist")

    op.drop_table("parking_events")
    op.drop_table("parking_searches")
    op.drop_table("parking_reports")
    op.drop_table("parking_status")
    op.drop_table("parking_locations")
    op.drop_table("users")
