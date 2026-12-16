"""Opt-in acceptance checks against real PostgreSQL/PostGIS.

Run from backend/ with TEST_DATABASE_URL pointing at a local test database:
    python -m pytest tests/test_db_postgis.py -q

The database must already have PostGIS installed. Each test creates and drops
only its own random schema; public application tables and the extension are
never removed. DATABASE_URL is deliberately NOT used as a fallback.
"""

from __future__ import annotations

import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from time import monotonic
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from db.models import HazardRecord, ModerationLog
from db.repository import DuplicateHazardError, HazardRepository
from schemas import Coord, HazardCategory, HazardCreate, HazardModerationUpdate


BACKEND_DIR = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)


def migration_config(connection, schema: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["connection"] = connection
    cfg.attributes["version_table_schema"] = schema
    return cfg


@pytest.fixture
def postgis():
    """Isolate even migration/version-table operations from existing schemas."""
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set TEST_DATABASE_URL to opt in to real PostgreSQL/PostGIS tests")
    url = make_url(dsn)
    if url.get_backend_name() != "postgresql":
        pytest.fail("TEST_DATABASE_URL must select PostgreSQL; SQLite is not a substitute")

    admin = create_engine(url, poolclass=NullPool, connect_args={"connect_timeout": 5})
    schema = "sb_test_" + uuid4().hex
    engine = None
    created = False
    try:
        with admin.begin() as conn:
            extension_schema = conn.scalar(text(
                "SELECT n.nspname FROM pg_extension e "
                "JOIN pg_namespace n ON n.oid = e.extnamespace "
                "WHERE e.extname = 'postgis'"
            ))
            if not extension_schema:
                pytest.fail("Install PostGIS in this test database before running acceptance tests")
            if not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", extension_schema):
                pytest.fail("Use a simple PostGIS schema name in the local test database")
            # schema is generated here, not taken from user input.
            conn.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
        created = True

        engine = create_engine(
            url,
            poolclass=NullPool,
            isolation_level="READ COMMITTED",
            connect_args={
                "connect_timeout": 5,
                "options": (
                    f"-csearch_path={schema},{extension_schema},public "
                    "-cstatement_timeout=15000"
                ),
            },
        )
        with engine.begin() as conn:
            assert conn.scalar(text("SELECT current_schema()")) == schema
            command.upgrade(migration_config(conn, schema), "head")
        yield engine, schema
    finally:
        if engine is not None:
            engine.dispose()
        if created:
            with admin.begin() as conn:
                # Drop only the exact schema created by this fixture.
                conn.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
        admin.dispose()


def payload(*, lat=42.875, lon=74.603, category=HazardCategory.ice):
    return HazardCreate(
        category=category,
        severity=3,
        description="Проверка базы: гололёд на тротуаре",
        location=Coord(lat=lat, lon=lon),
    )


def create_committed(engine: Engine):
    with Session(engine) as session, session.begin():
        return HazardRepository(session).create_pending(payload(), now=NOW)


def test_migration_generated_geometry_and_spatial_indexes(postgis):
    engine, schema = postgis
    hazard = create_committed(engine)
    with engine.connect() as conn:
        assert set(inspect(conn).get_table_names(schema=schema)) == {
            "hazards", "moderation_log", "reports", "road_segments", "segment_risk",
            "alembic_version",
        }
        assert conn.scalar(text(f'SELECT version_num FROM "{schema}".alembic_version'))
        row = conn.execute(text(
            "SELECT ST_X(geom), ST_Y(geom), ST_SRID(geom), GeometryType(geom) "
            "FROM hazards WHERE id = :id"
        ), {"id": hazard.id}).one()
        assert tuple(row) == (74.603, 42.875, 4326, "POINT")
        indexes = dict(conn.execute(text(
            "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = :schema"
        ), {"schema": schema}).all())
        for name in ("ix_hazards_geom", "ix_reports_geom", "ix_road_segments_geom"):
            assert "USING gist" in indexes[name]

    with Session(engine) as session, session.begin():
        row = session.get(HazardRecord, hazard.id)
        row.lat, row.lon = 42.876, 74.604
    with engine.connect() as conn:
        assert tuple(conn.execute(text(
            "SELECT ST_X(geom), ST_Y(geom) FROM hazards WHERE id = :id"
        ), {"id": hazard.id}).one()) == (74.604, 42.876)


def test_commit_persists_and_uncommitted_insert_is_rolled_back(postgis):
    engine, _ = postgis
    hazard = create_committed(engine)
    # NullPool gives each Session a new physical PostgreSQL connection.
    with Session(engine) as session:
        assert session.get(HazardRecord, hazard.id).status == "pending"
        uncommitted = HazardRepository(session).create_pending(
            payload(lat=42.89, lon=74.62), now=NOW
        )
        # Closing the Session without commit must discard this second insert.
    with Session(engine) as session:
        assert session.get(HazardRecord, hazard.id) is not None
        assert session.get(HazardRecord, uncommitted.id) is None


def test_moderation_lifecycle_and_exact_expiry_boundary(postgis):
    engine, _ = postgis
    hazard = create_committed(engine)
    deadline = NOW + timedelta(hours=1)
    with Session(engine) as session:
        repo = HazardRepository(session)
        assert repo.list_public(now=NOW) == []
        assert repo.list_for_routing(now=NOW) == []
    with Session(engine) as session, session.begin():
        approved, changed = HazardRepository(session).moderate(
            hazard.id,
            HazardModerationUpdate(status="approved", expires_at=deadline),
            actor="acceptance-test", now=NOW,
        )
        assert approved.status == "approved"
        assert changed is True
    with Session(engine) as session, session.begin():
        repo = HazardRepository(session)
        assert [h.id for h in repo.list_public(now=NOW)] == [hazard.id]
        assert [h.id for h in repo.list_for_routing(now=NOW)] == [hazard.id]
        repeated, changed = repo.moderate(
            hazard.id, HazardModerationUpdate(status="approved"), now=NOW,
        )
        assert changed is False
        assert repeated.expires_at == deadline
        assert session.scalar(select(func.count(ModerationLog.id))) == 1
        assert repo.list_public(now=deadline) == []
        assert repo.list_for_routing(now=deadline) == []


def test_request_failure_rolls_back_status_and_audit_together(postgis):
    engine, _ = postgis
    hazard = create_committed(engine)
    with pytest.raises(RuntimeError, match="simulated request failure"):
        with Session(engine) as session, session.begin():
            HazardRepository(session).moderate(
                hazard.id, HazardModerationUpdate(status="approved"), now=NOW,
            )
            raise RuntimeError("simulated request failure")
    with Session(engine) as session:
        assert session.get(HazardRecord, hazard.id).status == "pending"
        assert session.scalar(select(func.count(ModerationLog.id))) == 0


def test_database_enforces_checks_and_foreign_keys(postgis):
    engine, _ = postgis
    base = {
        "category": "ice", "severity": 3, "description": "Проверка ограничений БД",
        "lat": 42.875, "lon": 74.603, "status": "pending", "source": "real",
        "created_at": NOW, "updated_at": NOW,
    }
    for invalid in ({"severity": 0}, {"lat": 100}, {"description": "  "},
                    {"status": "verified"}, {"source": "unknown"}):
        with pytest.raises(IntegrityError):
            with Session(engine) as session, session.begin():
                session.add(HazardRecord(**(base | invalid)))
                session.flush()
    with pytest.raises(IntegrityError):
        with Session(engine) as session, session.begin():
            session.add(ModerationLog(
                hazard_id=uuid4(), action="approved", old_status="pending",
                new_status="approved", actor="acceptance-test", created_at=NOW,
            ))
            session.flush()


def test_concurrent_duplicate_requests_commit_exactly_one_hazard(postgis):
    engine, _ = postgis
    first_inserted, second_started, release_first = Event(), Event(), Event()
    second_pid = []

    def first_request():
        with Session(engine) as session, session.begin():
            HazardRepository(session).create_pending(payload(), now=NOW)
            first_inserted.set()
            if not release_first.wait(20):
                raise TimeoutError("First transaction was not released")
        return "created"

    def second_request():
        try:
            with Session(engine) as session, session.begin():
                second_pid.append(session.scalar(text("SELECT pg_backend_pid()")))
                second_started.set()
                HazardRepository(session).create_pending(payload(), now=NOW)
            return "created"
        except DuplicateHazardError:
            return "duplicate"

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(first_request)
        second = None
        observed_lock = False
        try:
            assert first_inserted.wait(5), "First transaction did not create its row"
            second = workers.submit(second_request)
            assert second_started.wait(5), "Second transaction did not start"
            deadline = monotonic() + 5
            while monotonic() < deadline:
                with engine.connect() as conn:
                    observed_lock = bool(conn.scalar(text(
                        "SELECT wait_event_type = 'Lock' AND wait_event = 'advisory' "
                        "FROM pg_stat_activity WHERE pid = :pid"
                    ), {"pid": second_pid[0]}))
                if observed_lock or second.done():
                    break
                Event().wait(0.01)
        finally:
            release_first.set()
        assert first.result(timeout=10) == "created"
        assert second is not None
        second_result = second.result(timeout=10)
    assert observed_lock, "Concurrent duplicate check must wait for the first transaction"
    assert second_result == "duplicate"
    with Session(engine) as session:
        assert session.scalar(select(func.count(HazardRecord.id))) == 1


def test_alembic_metadata_has_no_pending_schema_changes(postgis):
    engine, schema = postgis
    with engine.begin() as conn:
        # Uses the same env.py and filters as the team's regular Alembic command.
        command.check(migration_config(conn, schema))


def test_migration_roundtrip_preserves_postgis_extension(postgis):
    engine, schema = postgis
    with engine.begin() as conn:
        cfg = migration_config(conn, schema)
        command.downgrade(cfg, "base")
        assert set(inspect(conn).get_table_names(schema=schema)) == {"alembic_version"}
        assert conn.scalar(text("SELECT count(*) FROM pg_extension WHERE extname = 'postgis'")) == 1
        command.upgrade(cfg, "head")
        assert "hazards" in inspect(conn).get_table_names(schema=schema)
