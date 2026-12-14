# SafeBishkek Dataset v1.0

OSM: (c) OpenStreetMap contributors, https://www.openstreetmap.org/copyright, ODbL. Snapshot: 2026-12-14T18:34:53Z . Approximate bounding box, not administrative boundary. Weather and air: Open-Meteo model snapshots, https://open-meteo.com/; not street measurements. Ice not confirmed.

Raw files are unchanged except filename normalization. GeoJSON coordinates are longitude, latitude. road_segments includes all highway ways, not necessarily walkable. street_lighting contains explicit lit tags; sidewalks contains explicit sidewalk tags or footway=sidewalk; absence from these layers is not evidence of absence. Null means unknown. Side-specific tags retain OSM way direction.

Routing integration: join graph edges road_id (convert to string) to routing_road_attributes.json roads keys. Unmatched IDs remain unknown. ID matching does not verify geometry or routing behavior. Backend originals are deliberately not duplicated or modified. No safety weights assigned. quality_report.json records counts, not field-survey coverage. Environment valid_at is model valid time. Backend integration and tests pending.
