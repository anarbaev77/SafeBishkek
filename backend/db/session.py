"""SQLAlchemy Session factory for FastAPI request-scoped dependency injection."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from config import settings


def make_session_factory(database_url: str | None = None) -> sessionmaker[Session]:
    """Build a factory; no database connection is made until first use."""
    url = database_url or settings.database_url
    options = {"pool_pre_ping": True}
    if make_url(url).get_backend_name() == "postgresql":
        # Advisory-locked duplicate checks need a fresh snapshot after waiting.
        options["isolation_level"] = "READ COMMITTED"
    engine = create_engine(url, **options)
    return sessionmaker(bind=engine, expire_on_commit=False, autoflush=True)


@lru_cache(maxsize=1)
def _session_factory() -> sessionmaker[Session]:
    return make_session_factory()


def get_session() -> Iterator[Session]:
    """FastAPI Depends(get_session): provide and clean up a request Session.

    Mutating API handlers must use `with session.begin(): ...` to COMMIT before
    sending a successful HTTP response. A session left uncommitted is rolled back.
    Use synchronous `def` handlers or explicitly move blocking SQL to a worker.
    """
    with _session_factory()() as session:
        try:
            yield session
        finally:
            session.rollback()
