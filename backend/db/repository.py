"""Synchronous hazard persistence for API Contract v1.2.

Endpoints in Issue #4 can use this repository with a SQLAlchemy Session.
`session.flush()` is used, NOT `session.commit()`: one request owns the full
transaction, including its moderation audit record.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import asin, cos, radians, sin, sqrt
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from schemas import (
    Coord, Hazard, HazardCategory, HazardCreate, HazardModerationUpdate,
    HazardStatus, HazardSource,
)
from .models import HazardRecord, ModerationLog, utc_now


# Stable two-integer PostgreSQL advisory-lock keys. Do not use Python hash(),
# whose randomized values differ between worker processes. Serializing only
# creation within a category is sufficient for the MVP's duplicate window.
_DUPLICATE_LOCK_NAMESPACE = 0x53424648
_DUPLICATE_CATEGORY_KEYS = {
    "sidewalk": 1,
    "ice": 2,
    "air_quality": 3,
    "lighting": 4,
    "obstacle": 5,
}


class DuplicateHazardError(Exception):
    """HTTP 409 DUPLICATE_HAZARD; duplicate location/category in recent window."""


class HazardNotFoundError(Exception):
    """HTTP 404 NOT_FOUND."""


class InvalidModerationTransitionError(Exception):
    """HTTP 409 INVALID_STATUS_TRANSITION."""


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        # SQLite tests drop timezone info; PostgreSQL TIMESTAMPTZ does not.
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Haversine distance; enough accuracy for a small MVP duplicate window."""
    dlat, dlon = radians(lat2 - lat1), radians(lon2 - lon1)
    lat1r, lat2r = radians(lat1), radians(lat2)
    a = sin(dlat / 2) ** 2 + cos(lat1r) * cos(lat2r) * sin(dlon / 2) ** 2
    return 2 * 6_371_000 * asin(min(1.0, sqrt(max(0.0, a))))


def _applies_to_routing(row: HazardRecord, now: datetime) -> bool:
    expires_at = _aware(row.expires_at)
    return (
        row.status == "approved"
        and row.source != "demo"
        and (expires_at is None or expires_at > now)
    )


def as_hazard(row: HazardRecord) -> Hazard:
    """Return the Pydantic model already defined by Backend; no new API shape."""
    return Hazard(
        id=row.id,
        category=row.category,
        severity=row.severity,
        status=row.status,
        source=row.source,
        description=row.description,
        location=Coord(lat=row.lat, lon=row.lon),
        created_at=_aware(row.created_at),
        updated_at=_aware(row.updated_at),
        expires_at=_aware(row.expires_at),
    )


class HazardRepository:
    def __init__(self, session: Session):
        self.session = session

    def create_pending(
        self,
        payload: HazardCreate,
        *,
        now: datetime | None = None,
        duplicate_radius_m: float = 50.0,
        duplicate_window_minutes: int = 60,
    ) -> Hazard:
        """Create an untrusted user hazard (source=real, status=pending).

        Caller must validate the supported Bishkek region and rate limit at API
        boundary. On PostgreSQL, same-category creations are serialized by a
        transaction advisory lock until the caller commits or rolls back.
        Use READ COMMITTED isolation so the duplicate query after a wait sees
        the previous creator's commit. SQLite only supports sequential tests.
        """
        if self.session.get_bind().dialect.name == "postgresql":
            self.session.execute(
                select(
                    func.pg_advisory_xact_lock(
                        _DUPLICATE_LOCK_NAMESPACE,
                        _DUPLICATE_CATEGORY_KEYS[payload.category.value],
                    )
                )
            )
        # Take the wall clock after obtaining the lock, not before a wait.
        t = _aware(now or utc_now())
        recent = self.session.scalars(
            select(HazardRecord).where(
                HazardRecord.category == payload.category.value,
                HazardRecord.status.in_(["pending", "approved"]),
                HazardRecord.source != "demo",
                HazardRecord.created_at >= t - timedelta(minutes=duplicate_window_minutes),
                or_(HazardRecord.expires_at.is_(None), HazardRecord.expires_at > t),
            )
        ).all()
        for other in recent:
            if _distance_m(
                payload.location.lat, payload.location.lon, other.lat, other.lon
            ) <= duplicate_radius_m:
                raise DuplicateHazardError("Same-category recent hazard within duplicate radius")

        record = HazardRecord(
            category=payload.category.value,
            severity=payload.severity,
            description=payload.description,
            lat=payload.location.lat,
            lon=payload.location.lon,
            source="real",
            status="pending",
            created_at=t,
            updated_at=t,
        )
        self.session.add(record)
        self.session.flush()
        return as_hazard(record)

    def list_public(
        self, *, category: HazardCategory | None = None,
        now: datetime | None = None, include_demo: bool = False,
    ) -> list[Hazard]:
        """Only approved, unexpired hazards; never expose pending/rejected."""
        t = _aware(now or utc_now())
        conditions = [
            HazardRecord.status == "approved",
            or_(HazardRecord.expires_at.is_(None), HazardRecord.expires_at > t),
        ]
        if category is not None:
            conditions.append(HazardRecord.category == category.value)
        if not include_demo:
            conditions.append(HazardRecord.source != "demo")
        records = self.session.scalars(
            select(HazardRecord).where(and_(*conditions)).order_by(HazardRecord.created_at.desc())
        ).all()
        return [as_hazard(r) for r in records]

    def list_for_routing(self, *, now: datetime | None = None) -> list[Hazard]:
        """GIS consumes only approved, unexpired, non-demo records."""
        return self.list_public(now=now, include_demo=False)

    def list_moderation(self, *, status: HazardStatus = HazardStatus.pending) -> list[Hazard]:
        """Authenticated moderator queue (includes expired)."""
        rows = self.session.scalars(
            select(HazardRecord)
            .where(HazardRecord.status == status.value)
            .order_by(HazardRecord.created_at.asc())
        ).all()
        return [as_hazard(r) for r in rows]

    def moderate(
        self,
        hazard_id: UUID,
        payload: HazardModerationUpdate,
        *, actor: str = "moderator", now: datetime | None = None,
    ) -> tuple[Hazard, bool]:
        """Moderate and audit atomically; return (hazard, routing_input_changed).

        Called inside a request-owned transaction; `with_for_update()` locks
        the record on PostgreSQL. Repeating the same status with omitted or
        unchanged expires_at is a no-op, including a retry after expiration.
        Explicitly changing expires_at with the same status is a new PATCH:
        validate and audit that change. Omitted expiry is preserved; null
        clears it. A different final status still raises a conflict.

        The bool describes changed non-demo, applicable routing input; it does
        not commit or refresh a routing cache. The API must commit and ensure
        the next calculation reads these data before reporting
        routing_data_updated=true to its caller.
        """
        row = self.session.scalar(
            select(HazardRecord)
            .where(HazardRecord.id == hazard_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise HazardNotFoundError(f"Hazard {hazard_id} not found")

        # Validation uses the time after any row-lock wait has completed.
        t = _aware(now or utc_now())
        new_status = payload.status.value
        old_expiry = _aware(row.expires_at)
        expiry_supplied = "expires_at" in payload.model_fields_set
        new_expiry = _aware(payload.expires_at) if expiry_supplied else old_expiry
        same_status = row.status == new_status
        if same_status and new_expiry == old_expiry:
            return as_hazard(row), False
        if not same_status and row.status != "pending":
            raise InvalidModerationTransitionError(f"Cannot change {row.status} to {new_status}")

        if expiry_supplied and new_expiry is not None and new_expiry <= t:
            raise ValueError("expires_at must be in the future")

        was_applicable = _applies_to_routing(row, t)
        old_status = row.status
        row.status = new_status
        if expiry_supplied:
            row.expires_at = new_expiry
        row.updated_at = t
        expiry_comment = None
        if new_expiry != old_expiry:
            old_text = old_expiry.isoformat() if old_expiry is not None else "null"
            new_text = new_expiry.isoformat() if new_expiry is not None else "null"
            expiry_comment = f"expires_at changed from {old_text} to {new_text}"
        self.session.add(
            ModerationLog(
                hazard_id=row.id,
                action="expiry_updated" if same_status else new_status,
                old_status=old_status,
                new_status=new_status,
                actor=actor,
                comment=expiry_comment,
                created_at=t,
            )
        )
        self.session.flush()
        routing_input_changed = was_applicable or _applies_to_routing(row, t)
        return as_hazard(row), routing_input_changed
