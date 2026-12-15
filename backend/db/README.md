# SafeBishkek — Issue #6 (PostgreSQL/PostGIS), patch 1.1

This database addition **does not modify** Backend's `main.py`, `router.py`,
`routing.py`, `schemas.py`, `config.py`, or `incidents_store.py`. It follows the
approved `docs/API_CONTRACT_v1.2.md`; backend API integration is Issue #4.
It requires the compatible `config.py` and `schemas.py` from the supplied
Issue #4 backend snapshot. It is not a complete standalone FastAPI application.
The original `0001_safebishkek` migration is unchanged in this revision.

## Source of truth / scope

- **`hazards`** — API v1.2 canonical records (new reports start as `pending`,
  become `approved`/`rejected` via moderation). UUID; `lat`/`lon` WGS84;
  PostGIS `geom` generated automatically; only approved unexpired records are
  public. Demo records are excluded from public/routing by default.
- **`moderation_log`** — audit of status changes (actor, prior/new state).
- **`reports`** — reserved for the *separate reports lifecycle* described in TZ
  v2.0. **Not used by the approved v1.2 `/api/hazards` flow**; do not create
  duplicate rows here automatically. This prevents two contradictory sources.
- **`road_segments`**, **`segment_risk`** — GIS-ready schema from TZ v2.0. **No
  graph import or risk calculations are performed here.** The current graph
  JSON remains canonical until GIS owner agrees on one stable edge key.
- PostGIS geometry is WGS84 (`SRID 4326`); measure distances in metres via
  `::geography`/`ST_Transform` at query time; do not compute planar metres in
  degrees.

## Local setup (Windows / PowerShell, from `backend/`)

Requires Docker Desktop (with Compose) and Python 3.11+.

1. Activate the project's virtual environment, then run
   `python -m pip install -r requirements-db-test.txt` (and existing backend deps).
2. Append the two variables from `.env.db.example` to your existing `.env`.
   Change the sample password in both values. Keep `.env` out of Git.
3. `docker compose -f docker-compose.db.yml up -d`
4. `python -m alembic -c alembic.ini upgrade head`
5. `python -m alembic -c alembic.ini current`
6. `python -m pytest tests/test_db.py -q`

Use the same virtual environment for pip, Alembic, tests and Uvicorn. Start the
API from `backend/` with
`python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000` after #4 is ready.
Keep application imports `from config`, `from schemas`, `from db...` and relative
imports within `db`. See `POSTGIS_TESTS.md` for the real database acceptance run.

**Never call `Base.metadata.create_all()` on production.** Alembic creates the
PostGIS extension, generated geometry columns, checks and GiST indexes.

## Integration with Issue #4 (agreed interface)

Use `Session` and `HazardRepository` from `db/` without touching ORM internals:

```python
from fastapi import Depends
from sqlalchemy.orm import Session
from db.session import get_session
from db.repository import HazardRepository
from schemas import HazardCreate

# A synchronous `def` FastAPI handler can inject a request-owned session.
def create_hazard(payload: HazardCreate, session: Session = Depends(get_session)):
    with session.begin():
        result = HazardRepository(session).create_pending(payload)
    return result
```

Methods:
- `create_pending(HazardCreate) -> schemas.Hazard`, flushes but does not commit;
  sets `status=pending`, `source=real`, UUID and UTC timestamps. Raises
  `DuplicateHazardError` for same category within 50 m/60 minutes.
- `list_public(category=None) -> list[schemas.Hazard]`, approved and unexpired,
  not demo. `list_for_routing()` is the same safe subset.
- `list_moderation(status=HazardStatus.pending)` authenticated queue.
- `moderate(uuid, HazardModerationUpdate, actor="moderator") -> (Hazard, bool)`;
  the bool signals a change to applicable, non-demo routing input. It is false
  for an unchanged retry and an approval that remains expired or demo. It does
  not confirm a committed transaction or a refreshed routing cache.
- Repeating the same status with omitted/identical expiry is idempotent, even
  when the original expiry has elapsed. Supplying a different `expires_at`
  with that status is a new PATCH: it updates expiry and audit; `null` clears
  expiry, omission preserves it, a new past date is invalid. This applies the
  contract's optional-expiry rules without silently ignoring that field.
- `get_session()` provides and closes a request-scoped Session. **Write endpoints
  commit explicitly** via `with session.begin():` before returning success.
  It rolls back uncommitted work. Translate domain exceptions to the unified
  v1.2 HTTP error envelope in the API layer.

**IMPORTANT:** the repository is synchronous. Use a normal FastAPI `def` route
(Starlette threadpool) or explicitly use a threadpool from an `async def`
route. Never block the async event loop with synchronous SQL queries.

The API layer still owns: moderator token authentication, rate limiting, service
area coverage, input validation, error response mapping, Swagger/OpenAPI, CORS,
import of demo seed, cache invalidation on moderation, and loading live hazards
into routing. These are **not** magically implemented by the database schema.

**Concurrent creation:** on PostgreSQL, `create_pending` takes a transaction
advisory lock with stable per-category keys before checking duplicates. The
session factory selects READ COMMITTED so a waiting creator sees the preceding
commit. All API creations must use this repository and transaction pattern;
direct SQL bypasses the application lock. The concurrency test is in
`tests/test_db_postgis.py` and still requires a real PostgreSQL run.

**Schema reflection:** models include the generated points and all GiST indexes.
Alembic filters comparisons to this module's five tables, preserving PostGIS
extension tables and unrelated tables. Always review generated migrations.
SQLite test points deliberately evaluate to NULL; SQLite tests do not emulate
PostGIS geometry, spatial indexes or row/advisory locks.

## Tests / limits

`tests/test_db.py` uses an in-memory SQLite **only for ORM/repository unit
logic**; it does not test PostGIS, Docker connectivity or Alembic against real
PostgreSQL. A full acceptance test must run `alembic upgrade head` against the
PostGIS container, check geometry and indexes, and repeat create → moderate →
public GET against the running API. Do not mark Issue #6 fully integrated until
this check succeeds.

Run real database checks explicitly with `TEST_DATABASE_URL` and
`python -m pytest tests/test_db_postgis.py -q -rs`. The suite skips when that
variable is absent; skips are not PostgreSQL passes. Each check uses a unique
temporary schema and cleans up only that schema. Use a local test database with
PostGIS already installed. See `VALIDATION.md` for the measured results.

**Healthcheck caveat:** `main.py` in the supplied intermediate Backend reports
`db="not_configured"`. Issue #4 must replace it with a real database health
query; never return `db="connected"` if the database is down.
