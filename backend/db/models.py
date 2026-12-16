"""SQLAlchemy 2.0 models for the approved SafeBishkek v1.2 API.

PostGIS geometry columns for hazards and reports are GENERATED from lat/lon.
The metadata represents the existing migration, including spatial indexes, so
Alembic does not propose deleting generated columns. The OSM routing graph
remains in its existing local JSON format for the MVP.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Computed,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from .spatial import GeometryType, WGS84Point


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class HazardRecord(Base):
    __tablename__ = "hazards"
    __table_args__ = (
        CheckConstraint("category IN ('sidewalk','ice','air_quality','lighting','obstacle')", name="ck_hazards_category"),
        CheckConstraint("status IN ('pending','approved','rejected')", name="ck_hazards_status"),
        CheckConstraint("source IN ('real','model','demo')", name="ck_hazards_source"),
        CheckConstraint("severity BETWEEN 1 AND 5", name="ck_hazards_severity"),
        CheckConstraint("lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180", name="ck_hazards_coords"),
        CheckConstraint("length(trim(description)) BETWEEN 3 AND 500", name="ck_hazards_description_length"),
        Index("ix_hazards_public", "status", "expires_at", "category"),
        Index("ix_hazards_duplicate", "category", "created_at"),
        Index("ix_hazards_geom", "geom", postgresql_using="gist"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="real")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    geom: Mapped[str | None] = mapped_column(
        GeometryType("POINT", 4326), Computed(WGS84Point(), persisted=True),
        nullable=True, deferred=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    moderation_events: Mapped[list[ModerationLog]] = relationship(back_populates="hazard", cascade="all, delete-orphan")


class ModerationLog(Base):
    __tablename__ = "moderation_log"
    __table_args__ = (Index("ix_moderation_log_hazard_created", "hazard_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hazard_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("hazards.id", ondelete="CASCADE"), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    old_status: Mapped[str] = mapped_column(String(16), nullable=False)
    new_status: Mapped[str] = mapped_column(String(16), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False, default="moderator")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    hazard: Mapped[HazardRecord] = relationship(back_populates="moderation_events")


class ReportRecord(Base):
    """Reserved for the more detailed report lifecycle in TZ v2.0.

    API Contract v1.2 POST /hazards uses pending HazardRecord directly.
    Do NOT duplicate every v1.2 POST here unless a future contract requires it.
    """

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("category IN ('sidewalk','ice','air_quality','lighting','obstacle')", name="ck_reports_category"),
        CheckConstraint("status IN ('pending','approved','rejected')", name="ck_reports_status"),
        CheckConstraint("severity_suggested IS NULL OR severity_suggested BETWEEN 1 AND 5", name="ck_reports_severity"),
        CheckConstraint("lat BETWEEN -90 AND 90 AND lon BETWEEN -180 AND 180", name="ck_reports_coords"),
        Index("ix_reports_status_created", "status", "created_at"),
        Index("ix_reports_geom", "geom", postgresql_using="gist"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    hazard_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("hazards.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)
    geom: Mapped[str | None] = mapped_column(
        GeometryType("POINT", 4326), Computed(WGS84Point(), persisted=True),
        nullable=True, deferred=True,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity_suggested: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    client_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    origin: Mapped[str] = mapped_column(String(16), nullable=False, default="real")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class RoadSegment(Base):
    """Optional PostGIS copy of OSM edges; existing routing JSON remains canonical."""
    __tablename__ = "road_segments"
    __table_args__ = (
        CheckConstraint("length_m >= 0", name="ck_road_segments_length"),
        Index("ix_road_segments_osm_nodes", "osm_u", "osm_v", "osm_key"),
        Index("ix_road_segments_geom", "geom", postgresql_using="gist"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    osm_u: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    osm_v: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    osm_key: Mapped[int | None] = mapped_column(Integer, nullable=True)
    osm_way_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    length_m: Mapped[float] = mapped_column(Float, nullable=False)
    surface: Mapped[str | None] = mapped_column(String(80), nullable=True)
    smoothness: Mapped[str | None] = mapped_column(String(80), nullable=True)
    geom: Mapped[bytes] = mapped_column(GeometryType("LINESTRING", 4326), nullable=False)


class SegmentRisk(Base):
    """Optional storage for GIS risk results. GIS/ML defines weights/formula."""
    __tablename__ = "segment_risk"
    __table_args__ = (
        CheckConstraint("risk_score IS NULL OR risk_score BETWEEN 0 AND 100", name="ck_segment_risk_score"),
        CheckConstraint("data_coverage BETWEEN 0 AND 1", name="ck_segment_risk_coverage"),
    )

    segment_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("road_segments.id", ondelete="CASCADE"), primary_key=True)
    ice_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    sidewalk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    ice_state: Mapped[str | None] = mapped_column(String(32), nullable=True)
    sidewalk_state: Mapped[str | None] = mapped_column(String(32), nullable=True)
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    data_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
