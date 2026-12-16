"""Small PostGIS type adapter shared by models and schema reflection.

SQLite is supported only for repository unit tests. It stores no derived
geometry; the real generated points and spatial indexes require PostGIS.
"""

from sqlalchemy.dialects.postgresql.base import ischema_names
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql.expression import ColumnElement
from sqlalchemy.types import UserDefinedType


class GeometryType(UserDefinedType):
    cache_ok = True

    def __init__(self, kind: str = "LINESTRING", srid: int = 4326):
        self.kind = str(kind).upper()
        self.srid = int(srid)

    def get_col_spec(self, **kw) -> str:
        return f"geometry({self.kind},{self.srid})"


@compiles(GeometryType, "sqlite")
def _sqlite_geometry(element, compiler, **kw):
    return "BLOB"


class WGS84Point(ColumnElement):
    """Generated expression matching the already-issued 0001 migration."""

    type = GeometryType("POINT", 4326)
    inherit_cache = True


@compiles(WGS84Point)
def _point_expression(element, compiler, **kw):
    return "st_setsrid(st_makepoint(lon, lat), 4326)"


@compiles(WGS84Point, "sqlite")
def _sqlite_point_expression(element, compiler, **kw):
    # Deliberately no spatial emulation. Only PostGIS acceptance tests assert it.
    return "NULL"


# Let SQLAlchemy/Alembic reflect the extension type instead of treating it as
# NullType. Preserve another adapter if the embedding application registered it.
ischema_names.setdefault("geometry", GeometryType)
