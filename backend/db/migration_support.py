"""Limit Alembic comparisons to the five tables owned by this module."""

from .spatial import GeometryType

MANAGED_TABLES = frozenset({
    "hazards", "moderation_log", "reports", "road_segments", "segment_risk",
})


def include_name(name, type_, parent_names):
    # Never generate DROP operations for extension tables or another app.
    if type_ == "table":
        return name in MANAGED_TABLES
    return True


def render_item(type_, obj, autogen_context):
    if type_ == "type" and isinstance(obj, GeometryType):
        autogen_context.imports.add("from db.spatial import GeometryType")
        return f"GeometryType({obj.kind!r}, {obj.srid})"
    return False
