
from __future__ import annotations

from enum import Enum
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)


# ==========================================
# ОБЩИЕ ТИПЫ
# ==========================================

Latitude = Annotated[
    float,
    Field(ge=-90, le=90, allow_inf_nan=False),
]

Longitude = Annotated[
    float,
    Field(ge=-180, le=180, allow_inf_nan=False),
]

RiskScore = Annotated[
    float,
    Field(ge=0, le=100, allow_inf_nan=False),
]

DataCoverage = Annotated[
    float,
    Field(ge=0, le=1, allow_inf_nan=False),
]

NonNegativeNumber = Annotated[
    float,
    Field(ge=0, allow_inf_nan=False),
]

FiniteNumber = Annotated[
    float,
    Field(allow_inf_nan=False),
]

HazardSeverity = Annotated[
    int,
    Field(strict=True, ge=1, le=5),
]

HazardDescription = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=3,
        max_length=500,
    ),
]


# ==========================================
# КООРДИНАТЫ
# ==========================================

class Coord(BaseModel):
    lat: Latitude
    lon: Longitude


class SnappedCoord(Coord):
    snapped_node_id: str


# ==========================================
# HEALTH CHECK
# ==========================================

class HealthResponse(BaseModel):
    status: Literal["ok"]
    db: Literal["connected"]
    service: Literal["safebishkek-backend"]
    version: Literal["1.2.0"]


# ==========================================
# ПОИСК МЕСТ
# ==========================================

class Place(Coord):
    id: str
    name: str
    category: str


class PlacesResponse(BaseModel):
    items: list[Place]


# ==========================================
# МАРШРУТИЗАЦИЯ
# ==========================================

class RiskLevel(str, Enum):
    low = "low"
    moderate = "moderate"
    high = "high"
    critical = "critical"


class SaferUnavailableReason(str, Enum):
    no_safer_route_within_1_5x_distance = (
        "no_safer_route_within_1_5x_distance"
    )
    no_risk_reduction = "no_risk_reduction"


class RouteQuery(BaseModel):
    from_lat: Latitude
    from_lon: Longitude
    to_lat: Latitude
    to_lon: Longitude


class LineStringGeometry(BaseModel):
    type: Literal["LineString"] = "LineString"

    coordinates: list[
        tuple[Longitude, Latitude]
    ] = Field(min_length=2)


class RouteDetails(BaseModel):
    distance_m: NonNegativeNumber
    duration_sec: NonNegativeNumber

    risk_score: RiskScore
    max_segment_risk: RiskScore
    risk_level: RiskLevel
    data_coverage: DataCoverage

    geometry: LineStringGeometry

    warnings: list[str]
    summary: str


class RouteResponse(BaseModel):
    origin: SnappedCoord
    destination: SnappedCoord

    shortest: RouteDetails
    safer: RouteDetails | None

    safer_unavailable_reason: (
        SaferUnavailableReason | None
    )


# ==========================================
# КАТЕГОРИИ ОПАСНОСТЕЙ
# ==========================================

class HazardCategory(str, Enum):
    sidewalk = "sidewalk"
    ice = "ice"
    air_quality = "air_quality"
    lighting = "lighting"
    obstacle = "obstacle"


class HazardStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class HazardSource(str, Enum):
    real = "real"
    model = "model"
    demo = "demo"


class ModerationStatus(str, Enum):
    approved = "approved"
    rejected = "rejected"


# ==========================================
# СОЗДАНИЕ ОПАСНОСТИ
# ==========================================

class HazardCreate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    category: HazardCategory
    severity: HazardSeverity
    description: HazardDescription
    location: Coord


# ==========================================
# ПОЛНЫЙ ОБЪЕКТ ОПАСНОСТИ
# ==========================================

class Hazard(BaseModel):
    id: UUID

    category: HazardCategory
    severity: HazardSeverity

    status: HazardStatus
    source: HazardSource

    description: HazardDescription
    location: Coord

    created_at: AwareDatetime
    updated_at: AwareDatetime
    expires_at: AwareDatetime | None


class HazardsResponse(BaseModel):
    items: list[Hazard]


# ==========================================
# МОДЕРАЦИЯ
# ==========================================

class HazardModerationUpdate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    status: ModerationStatus
    expires_at: AwareDatetime | None = None


class HazardModerationResponse(BaseModel):
    hazard: Hazard
    routing_data_updated: bool


# ==========================================
# ДАННЫЕ ОКРУЖАЮЩЕЙ СРЕДЫ
# ==========================================

class EnvironmentResponse(BaseModel):
    temperature_c: FiniteNumber | None

    pm25: NonNegativeNumber | None
    pm10: NonNegativeNumber | None

    valid_at: AwareDatetime | None

    source: str
    data_type: str

    limitations: list[str]

    weather_valid_at: AwareDatetime | None = None
    air_quality_valid_at: AwareDatetime | None = None


# ==========================================
# ЕДИНЫЙ ФОРМАТ ОШИБОК
# ==========================================

class ErrorDetails(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | None
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetails
