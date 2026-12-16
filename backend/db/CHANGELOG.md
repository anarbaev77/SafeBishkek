# Issue #6 — patch 1.1, 2026-12-16 (Asia/Bishkek)

This revision replaces patch 1.0's database-module files for integration.
Repository method names, arguments and returned API schemas are unchanged.
The original `0001_create_safebishkek_tables.py` is byte-for-byte unchanged.
No teammate-owned API, configuration or routing file is included in the patch.

## Changes

- ORM metadata now describes the existing generated Point columns and GiST
  indexes, avoiding proposed deletion when the existing schema is compared.
  A small PostGIS type adapter handles reflection and migration rendering.
- Alembic comparisons are limited to the module's five managed tables.
  Test callers can supply an isolated connection and version-table schema.
- PostgreSQL duplicate creation uses a stable category-scoped advisory lock
  for the complete request transaction and READ COMMITTED isolation.
- Moderation reports changed applicable routing input, including demo and
  expiry exclusions. The API still owns commit and cache visibility.
- A same-status PATCH with a changed expiry now applies and audits that expiry;
  an exact repeat or omitted expiry remains a no-op. Conflicting final statuses
  still raise the existing transition error.
- Added 11 unit regression cases and eight opt-in PostGIS acceptance checks,
  separate test requirements and Windows run instructions.

## Integration note for #4

Use this complete patch revision, including new `db/spatial.py` and
`db/migration_support.py`; replacing just repository.py is not sufficient.
The API v1.2 field names, import convention and agreed launch command stay the
same. Update docs about expiry-edit semantics and use the bool from `moderate`
only after successful commit and routing-data/cache visibility.

## Remaining gate

The assistant environment could run Python unit tests and offline SQL
generation, but could not run a PostgreSQL/PostGIS server. Real migration,
reflection, geometry and concurrent-transaction checks remain pending. API
endpoints, Swagger, CORS and frontend integration remain part of #4/joint tests.
