"""Issue #6 repository unit checks. SQLite does not substitute PostGIS tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from db.models import Base, HazardRecord, ModerationLog
from db.repository import (
    DuplicateHazardError,
    HazardNotFoundError,
    HazardRepository,
    InvalidModerationTransitionError,
)
from schemas import Coord, HazardCategory, HazardCreate, HazardModerationUpdate, HazardStatus


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s
        s.rollback()
    engine.dispose()


def hazard_payload(*, lat=42.875, lon=74.603, category=HazardCategory.ice):
    return HazardCreate(
        category=category,
        severity=3,
        description="Гололед на тротуаре",
        location=Coord(lat=lat, lon=lon),
    )


def test_create_pending_is_not_public(session):
    repo = HazardRepository(session)
    hazard = repo.create_pending(hazard_payload())
    assert hazard.id
    assert hazard.status == "pending"
    assert hazard.source == "real"
    assert hazard.location.lat == 42.875
    assert repo.list_public() == []
    assert len(repo.list_moderation()) == 1


def test_moderation_creates_audit_and_publishes(session):
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload())
    approved, updated = repo.moderate(created.id, HazardModerationUpdate(status="approved"))
    assert updated is True
    assert approved.status == "approved"
    assert [x.id for x in repo.list_public()] == [created.id]
    log = session.scalar(select(ModerationLog))
    assert (log.old_status, log.new_status, log.action) == ("pending", "approved", "approved")
    assert repo.list_for_routing()[0].id == created.id


def test_duplicate_category_radius_and_window(session):
    repo = HazardRepository(session)
    start = datetime(2026, 12, 15, 18, 0, tzinfo=timezone.utc)
    repo.create_pending(hazard_payload(), now=start)
    with pytest.raises(DuplicateHazardError):
        repo.create_pending(hazard_payload(lat=42.8751), now=start + timedelta(minutes=2))
    # Other category is allowed at the same location.
    repo.create_pending(hazard_payload(category=HazardCategory.sidewalk), now=start)
    # Same category outside the time window is allowed.
    repo.create_pending(hazard_payload(), now=start + timedelta(minutes=61))


def test_pending_and_rejected_never_public(session):
    repo = HazardRepository(session)
    first = repo.create_pending(hazard_payload())
    second = repo.create_pending(hazard_payload(lat=42.88, lon=74.62))
    repo.moderate(second.id, HazardModerationUpdate(status="rejected"))
    assert repo.list_public() == []
    assert len(repo.list_moderation(status=HazardStatus.rejected)) == 1


def test_expired_excluded_from_public_and_routing(session):
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload())
    expires = datetime.now(timezone.utc) + timedelta(seconds=10)
    repo.moderate(created.id, HazardModerationUpdate(status="approved", expires_at=expires))
    assert len(repo.list_public(now=expires - timedelta(seconds=1))) == 1
    assert repo.list_public(now=expires) == []
    assert repo.list_for_routing(now=expires) == []


def test_repeated_same_status_idempotent_no_extra_log(session):
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload())
    repo.moderate(created.id, HazardModerationUpdate(status="approved"))
    _, changed = repo.moderate(created.id, HazardModerationUpdate(status="approved"))
    assert changed is False
    assert session.scalar(select(func.count(ModerationLog.id))) == 1


def test_invalid_status_transition_and_missing_id(session):
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload())
    repo.moderate(created.id, HazardModerationUpdate(status="rejected"))
    with pytest.raises(InvalidModerationTransitionError):
        repo.moderate(created.id, HazardModerationUpdate(status="approved"))
    with pytest.raises(HazardNotFoundError):
        repo.moderate(uuid4(), HazardModerationUpdate(status="approved"))


def test_moderation_expires_at_optional_does_not_erase_existing(session):
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload())
    rec = session.get(HazardRecord, created.id)
    deadline = datetime.now(timezone.utc) + timedelta(days=2)
    rec.expires_at = deadline
    updated, _ = repo.moderate(created.id, HazardModerationUpdate(status="approved"))
    assert updated.expires_at == deadline


def test_demo_never_public_by_default(session):
    repo = HazardRepository(session)
    row = HazardRecord(
        category="ice", severity=3, description="Демо гололед",
        lat=42.875, lon=74.603, status="approved", source="demo",
        created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    session.add(row)
    session.flush()
    assert repo.list_public() == []
    assert len(repo.list_public(include_demo=True)) == 1
    assert repo.list_for_routing() == []


def test_moderation_expiration_in_past_rejected(session):
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload())
    old = datetime.now(timezone.utc) - timedelta(hours=1)
    with pytest.raises(ValueError, match="future"):
        repo.moderate(created.id, HazardModerationUpdate(status="approved", expires_at=old))
    assert session.get(HazardRecord, created.id).status == "pending"


def test_transaction_commit_persists_between_sessions():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        with session.begin():
            created = HazardRepository(session).create_pending(hazard_payload())
    with Session(engine) as session:
        stored = session.get(HazardRecord, created.id)
        assert stored is not None
        assert stored.status == "pending"
    engine.dispose()


def test_transaction_rolls_back_when_moderation_raises():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        with session.begin():
            created = HazardRepository(session).create_pending(hazard_payload())
    with Session(engine) as session:
        with pytest.raises(ValueError):
            with session.begin():
                HazardRepository(session).moderate(
                    created.id,
                    HazardModerationUpdate(
                        status="approved",
                        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
                    ),
                )
    with Session(engine) as session:
        assert session.get(HazardRecord, created.id).status == "pending"
        assert session.scalar(select(func.count(ModerationLog.id))) == 0
    engine.dispose()


@pytest.mark.parametrize(
    ("source", "expiry_offset", "expected_change"),
    [
        ("demo", None, False),
        ("real", timedelta(seconds=-1), False),
        ("real", timedelta(0), False),
        ("model", None, True),
    ],
)
def test_moderation_flag_matches_applicable_routing_input(
    session, source, expiry_offset, expected_change,
):
    now = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload(), now=now)
    row = session.get(HazardRecord, created.id)
    row.source = source
    row.expires_at = None if expiry_offset is None else now + expiry_offset

    updated, changed = repo.moderate(
        created.id, HazardModerationUpdate(status="approved"), now=now,
    )

    assert updated.status == "approved"
    assert changed is expected_change
    assert bool(repo.list_for_routing(now=now)) is expected_change
    assert session.scalar(select(func.count(ModerationLog.id))) == 1


@pytest.mark.parametrize(
    ("status", "source", "expected_change"),
    [("approved", "real", True), ("rejected", "real", False), ("approved", "demo", False)],
)
def test_same_status_new_expiry_is_an_audited_patch(
    session, status, source, expected_change,
):
    start = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload(), now=start)
    session.get(HazardRecord, created.id).source = source
    repo.moderate(
        created.id,
        HazardModerationUpdate(status=status, expires_at=start + timedelta(days=1)),
        now=start,
    )
    changed_at = start + timedelta(minutes=1)
    new_expiry = start + timedelta(days=2)

    updated, changed = repo.moderate(
        created.id,
        HazardModerationUpdate(status=status, expires_at=new_expiry),
        now=changed_at,
    )

    assert changed is expected_change
    assert updated.expires_at == new_expiry
    assert updated.updated_at == changed_at
    logs = session.scalars(select(ModerationLog).order_by(ModerationLog.id)).all()
    assert len(logs) == 2
    assert (logs[-1].old_status, logs[-1].new_status) == (status, status)
    assert logs[-1].action == "expiry_updated"
    assert "expires_at changed" in logs[-1].comment

    # The same payload is a retry, not another modification.
    repeated, changed_again = repo.moderate(
        created.id,
        HazardModerationUpdate(status=status, expires_at=new_expiry),
        now=start + timedelta(minutes=2),
    )
    assert changed_again is False
    assert repeated.updated_at == changed_at
    assert session.scalar(select(func.count(ModerationLog.id))) == 2


def test_same_status_omitted_expiry_preserves_and_null_clears(session):
    start = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    expiry = start + timedelta(days=1)
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload(), now=start)
    repo.moderate(
        created.id,
        HazardModerationUpdate(status="approved", expires_at=expiry),
        now=start,
    )

    preserved, changed = repo.moderate(
        created.id, HazardModerationUpdate(status="approved"),
        now=start + timedelta(minutes=1),
    )
    assert changed is False
    assert preserved.expires_at == expiry
    assert preserved.updated_at == start

    cleared, changed = repo.moderate(
        created.id, HazardModerationUpdate(status="approved", expires_at=None),
        now=start + timedelta(minutes=2),
    )
    assert changed is True
    assert cleared.expires_at is None
    assert session.scalar(select(func.count(ModerationLog.id))) == 2


def test_identical_moderation_retry_after_expiration_is_still_noop(session):
    start = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    expiry = start + timedelta(minutes=1)
    payload = HazardModerationUpdate(status="approved", expires_at=expiry)
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload(), now=start)
    repo.moderate(created.id, payload, now=start)

    repeated, changed = repo.moderate(
        created.id, payload, now=expiry + timedelta(seconds=1),
    )
    assert changed is False
    assert repeated.expires_at == expiry
    assert repeated.updated_at == start
    assert session.scalar(select(func.count(ModerationLog.id))) == 1
    assert repo.list_for_routing(now=expiry) == []


def test_same_status_new_past_expiry_rejected_without_mutation(session):
    start = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    expiry = start + timedelta(days=1)
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload(), now=start)
    repo.moderate(
        created.id,
        HazardModerationUpdate(status="approved", expires_at=expiry),
        now=start,
    )

    with pytest.raises(ValueError, match="future"):
        repo.moderate(
            created.id,
            HazardModerationUpdate(status="approved", expires_at=start),
            now=start + timedelta(minutes=1),
        )

    preserved = repo.list_public(now=start)[0]
    assert preserved.expires_at == expiry
    assert preserved.updated_at == start
    assert session.scalar(select(func.count(ModerationLog.id))) == 1


def test_expiry_patch_can_reactivate_an_expired_approved_record(session):
    start = datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc)
    repo = HazardRepository(session)
    created = repo.create_pending(hazard_payload(), now=start)
    repo.moderate(
        created.id,
        HazardModerationUpdate(status="approved", expires_at=start + timedelta(minutes=1)),
        now=start,
    )
    later = start + timedelta(minutes=2)
    assert repo.list_for_routing(now=later) == []

    updated, changed = repo.moderate(
        created.id,
        HazardModerationUpdate(status="approved", expires_at=later + timedelta(days=1)),
        now=later,
    )
    assert changed is True
    assert [item.id for item in repo.list_for_routing(now=later)] == [updated.id]
    assert session.scalar(select(func.count(ModerationLog.id))) == 2
