"""Initial PostgreSQL/PostGIS schema for SafeBishkek Issue #6.

Revision ID: 0001_safebishkek
Revises:
"""
from alembic import op
import sqlalchemy as sa

from db.models import GeometryType

revision = "0001_safebishkek"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.create_table(
        "hazards",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("severity", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("category IN ('sidewalk','ice','air_quality','lighting','obstacle')", name="ck_hazards_category"),
        sa.CheckConstraint("status IN ('pending','approved','rejected')", name="ck_hazards_status"),
        sa.CheckConstraint("source IN ('real','model','demo')", name="ck_hazards_source"),
        sa.CheckConstraint("severity BETWEEN 1 AND 5", name="ck_hazards_severity"),
        sa.CheckConstraint("lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180", name="ck_hazards_coords"),
        sa.CheckConstraint("char_length(btrim(description)) BETWEEN 3 AND 500", name="ck_hazards_description_length"),
    )
    op.create_index("ix_hazards_public", "hazards", ["status", "expires_at", "category"])
    op.create_index("ix_hazards_duplicate", "hazards", ["category", "created_at"])
    op.execute(
        "ALTER TABLE hazards ADD COLUMN geom geometry(Point,4326) "
        "GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lon,lat),4326)) STORED"
    )
    op.create_index("ix_hazards_geom", "hazards", ["geom"], postgresql_using="gist")

    op.create_table(
        "moderation_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("hazard_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hazards.id", ondelete="CASCADE"), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("old_status", sa.String(16), nullable=False),
        sa.Column("new_status", sa.String(16), nullable=False),
        sa.Column("actor", sa.String(128), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_moderation_log_hazard_created", "moderation_log", ["hazard_id", "created_at"])

    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("hazard_id", sa.Uuid(as_uuid=True), sa.ForeignKey("hazards.id", ondelete="SET NULL"), nullable=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity_suggested", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("reject_reason", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.String(128), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("client_id", sa.String(128), nullable=True),
        sa.Column("origin", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("category IN ('sidewalk','ice','air_quality','lighting','obstacle')", name="ck_reports_category"),
        sa.CheckConstraint("status IN ('pending','approved','rejected')", name="ck_reports_status"),
        sa.CheckConstraint("severity_suggested IS NULL OR severity_suggested BETWEEN 1 AND 5", name="ck_reports_severity"),
        sa.CheckConstraint("lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180", name="ck_reports_coords"),
    )
    op.create_index("ix_reports_status_created", "reports", ["status", "created_at"])
    op.execute(
        "ALTER TABLE reports ADD COLUMN geom geometry(Point,4326) "
        "GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lon,lat),4326)) STORED"
    )
    op.create_index("ix_reports_geom", "reports", ["geom"], postgresql_using="gist")

    op.create_table(
        "road_segments",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("osm_u", sa.BigInteger(), nullable=True),
        sa.Column("osm_v", sa.BigInteger(), nullable=True),
        sa.Column("osm_key", sa.Integer(), nullable=True),
        sa.Column("osm_way_id", sa.String(64), nullable=True),
        sa.Column("length_m", sa.Float(), nullable=False),
        sa.Column("surface", sa.String(80), nullable=True),
        sa.Column("smoothness", sa.String(80), nullable=True),
        sa.Column("geom", GeometryType("LINESTRING", 4326), nullable=False),
        sa.CheckConstraint("length_m >= 0", name="ck_road_segments_length"),
    )
    op.create_index("ix_road_segments_osm_nodes", "road_segments", ["osm_u", "osm_v", "osm_key"])
    op.create_index("ix_road_segments_geom", "road_segments", ["geom"], postgresql_using="gist")

    op.create_table(
        "segment_risk",
        sa.Column("segment_id", sa.BigInteger(), sa.ForeignKey("road_segments.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("ice_score", sa.Float(), nullable=True),
        sa.Column("sidewalk_score", sa.Float(), nullable=True),
        sa.Column("ice_state", sa.String(32), nullable=True),
        sa.Column("sidewalk_state", sa.String(32), nullable=True),
        sa.Column("risk_score", sa.Float(), nullable=True),
        sa.Column("data_coverage", sa.Float(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("risk_score IS NULL OR risk_score BETWEEN 0 AND 100", name="ck_segment_risk_score"),
        sa.CheckConstraint("data_coverage BETWEEN 0 AND 1", name="ck_segment_risk_coverage"),
    )


def downgrade():
    # Preserve PostGIS extension: it may be shared with other apps/schemas.
    op.drop_table("segment_risk")
    op.drop_table("road_segments")
    op.drop_table("reports")
    op.drop_table("moderation_log")
    op.drop_table("hazards")
