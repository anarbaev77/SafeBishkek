# SafeBishkek GIS handoff - 2026-12-16

## Required file locations (matches Backend API v1.2 defaults)

- `backend/graph_bishkek.json` - source routing graph, **unmodified**, 105,239 nodes, 124,668 edges.
- `backend/places_clean.json` - source places, **unmodified**, 583 records.
- `Data/processed/service_area.geojson` - generated operational coverage polygon. **Approximate service area, not an administrative boundary.**

Extract the archive at the root of the SafeBishkek repository. Do **not** put `.env` files or moderator tokens into the archive/repository. Existing paths can instead be provided with `GRAPH_PATH`, `PLACES_PATH`, and `SERVICE_AREA_PATH` in server environment. On Linux `Data` and `data` are different directories.

## Audit results

- Largest navigable component (using the backend's current exclusion list): **101,401 of 105,239 nodes**, 96.35%.
- Navigable edges after current backend filtering: **121,743**.
- Connected components after filtering: **79**; largest component: **101,401 nodes**; **1,228 active nodes** belong to other components.
- Service-area footprint: **approximately 599.02 km2** around nodes in the largest navigable component (150 m grid). This is a provisional routing operational area. A 500 m snap check in the API still determines if an endpoint can be routed.
- Places inside coverage: **583 / 583**; the remaining records may still appear in location search but are outside this provisional routing area.
- Reported lighting known yes/no: **1.39%** of source edges; sidewalks `True`: **5.36%**. `False` is not evidence of sidewalk absence. Surface known: **20.90%**.
- All **124,668** edges lack detailed `geometry`/`coordinates` and `oneway`, `foot`, `access`. Route display will connect node positions by straight chords; original OSM curves and pedestrian restrictions cannot be inferred.
- Source contains **458 trunk** and **237 trunk_link** links. The current backend excludes all 695 from pedestrian routing using EXCLUDED_HIGHWAYS.

## Important operational notes

1. Keep the originals and perform end-to-end tests on the same version used by Backend; do not quietly rewrite risk/safety scores or fabricate missing tags.
2. Until accurate pedestrian access and original OSM geometries are available, label routing a **preliminary safety-based recommendation**, not a verified safe path.
3. Pass through the actual approval flow: submit hazard (pending) > moderator approves > GET /api/hazards shows approved > GET /api/routes changes measured risk where appropriate.
4. **Not all endpoints in the polygon are routable:** backend's nearest active-node ≤ 500 m check is authoritative. Points in separate connected components can have no route.
5. If live hosting is resource constrained, consider reducing the deployment graph to a clearly disclosed demo area. Do not shrink it silently without updating service area and places accordingly.

## Windows DLL policy workaround

If SQLAlchemy/Psycopg DLL loading is blocked on Windows, run Python/Alembic in a **Linux Docker container** (the database already uses PostGIS Docker). Avoid weakening Application Control. For production use a Dockerized backend with pinned dependencies.

## Generated statistics
See `GIS_AUDIT.json` for machine-readable results.

## Real routing smoke test (direct backend routing class, not HTTP/DB E2E)

The three tested coordinate pairs below all produced two routes on the provided graph:

| Case (lat,lon) | Shortest | Lower-risk alternative | Time |
|---|---|---|---|
| (42.871194,74.602002) to (42.868160,74.574072) | 2,572.5 m, risk 30.37 | 3,020.8 m, risk 11.98 | 3.02 s |
| (42.890082,74.611329) to (42.855730,74.627355) | 4,853.1 m, risk 28.05 | 5,269.1 m, risk 12.21 | 4.04 s |
| (42.864738,74.569595) to (42.875581,74.601587) | 3,826.3 m, risk 31.01 | 4,033.2 m, risk 15.62 | 2.96 s |

Risk scores are from the **provisional** API algorithm and must not be presented as objective pedestrian danger. Coverage of route attributes is generally low. Graph startup in this environment took ~7.63 s. On less powerful public hosting routing can be slower; add frontend loading state and benchmark there.

**Hazard response smoke test:** a synthetic approved, non-expired severity-5 obstacle at `(lon=74.590694, lat=42.867661)` increased the first case's shortest-route preliminary risk from **30.37 to 32.33**. This is only an in-memory routing test; DB moderation integration was separately accepted in the completed E2E. `GIS_DEMO_CASE.json` contains the exact payload and coordinates.
