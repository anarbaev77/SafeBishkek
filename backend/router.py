from __future__ import annotations

import json
import secrets
import time

from collections import defaultdict, deque
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from threading import Lock
from uuid import UUID

from fastapi import APIRouter, Header, Query, Request
from pydantic import ValidationError

from config import settings
from errors import ApiError
from routing import BishkekRouter

from schemas import (
    Place,
    PlacesResponse,
    RouteQuery,
    RouteResponse,
    Hazard,
    HazardCategory,
    HazardStatus,
    HazardSource,
    HazardCreate,
    HazardsResponse,
    HazardModerationUpdate,
    HazardModerationResponse,
    EnvironmentResponse,
    HealthResponse,
)


router = APIRouter(
    prefix="/api",
    tags=["SafeBishkek v1.2"],
)


# =========================================================
# Common helpers
# =========================================================

def utc_now():
    return datetime.now(timezone.utc)


def validation_error(message: str):
    return ApiError(
        status_code=400,
        code="VALIDATION_ERROR",
        message=message,
    )


def service_unavailable(message: str):
    return ApiError(
        status_code=503,
        code="SERVICE_UNAVAILABLE",
        message=message,
    )


def read_json(path: Path):
    try:
        return Path(path).read_text(
            encoding="utf-8-sig"
        )
    except (OSError, UnicodeError) as exc:
        raise service_unavailable(
            "Required data file is unavailable."
        ) from exc


def load_json(path: Path):
    try:
        return json.loads(read_json(path))
    except json.JSONDecodeError as exc:
        raise service_unavailable(
            "Required data file is invalid."
        ) from exc


# =========================================================
# Database integration
# =========================================================

def get_db_components():
    if not settings.database_url:
        raise service_unavailable(
            "Database is not configured."
        )

    try:
        from db.session import get_session
        from db.repository import (
            HazardRepository,
            DuplicateHazardError,
            HazardNotFoundError,
            InvalidModerationTransitionError,
        )

        from sqlalchemy.exc import SQLAlchemyError

    except ImportError as exc:
        raise service_unavailable(
            "Database integration is unavailable."
        ) from exc

    return (
        get_session,
        HazardRepository,
        DuplicateHazardError,
        HazardNotFoundError,
        InvalidModerationTransitionError,
        SQLAlchemyError,
    )


# =========================================================
# Moderator authorization
# =========================================================

def require_moderator(authorization: str | None):
    if not settings.moderator_token:
        raise service_unavailable(
            "Moderator authorization is not configured."
        )

    if not authorization:
        raise ApiError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Moderator authorization is required.",
        )

    scheme, separator, token = authorization.partition(" ")

    if (
        not separator
        or scheme.lower() != "bearer"
        or not token
        or not secrets.compare_digest(
            token.encode("utf-8"),
            settings.moderator_token.encode("utf-8"),
        )
    ):
        raise ApiError(
            status_code=401,
            code="UNAUTHORIZED",
            message="Invalid moderator credentials.",
        )


# =========================================================
# Rate limiting
# =========================================================

_rate_lock = Lock()
_rate_requests = defaultdict(deque)


def check_rate_limit(request: Request):
    client_ip = (
        request.client.host
        if request.client
        else "unknown"
    )

    now = time.monotonic()
    cutoff = now - 60.0

    with _rate_lock:
        expired_clients = []

        for key, timestamps in _rate_requests.items():
            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if not timestamps:
                expired_clients.append(key)

        for key in expired_clients:
            del _rate_requests[key]

        timestamps = _rate_requests[client_ip]

        if len(timestamps) >= settings.rate_limit_per_min:
            raise ApiError(
                status_code=429,
                code="RATE_LIMIT_EXCEEDED",
                message="Too many hazard submissions.",
            )

        timestamps.append(now)


# =========================================================
# Graph and places
# =========================================================

@lru_cache(maxsize=1)
def get_routing_engine():
    return BishkekRouter()


@lru_cache(maxsize=1)
def get_places():
    data = load_json(settings.places_path)

    if not isinstance(data, list):
        raise service_unavailable(
            "Places data has an invalid structure."
        )

    try:
        return tuple(
            Place.model_validate(
                {
                    **item,
                    "id": str(item["id"]),
                }
            )
            for item in data
        )

    except (ValidationError, KeyError, TypeError) as exc:
        raise service_unavailable(
            "Places data contains invalid records."
        ) from exc


# =========================================================
# Service area validation
# =========================================================

def load_service_area():
    if not settings.service_area_path.exists():
        raise service_unavailable(
            "Service area boundaries are unavailable."
        )

    data = load_json(settings.service_area_path)

    try:
        from shapely.geometry import shape

    except ImportError as exc:
        raise service_unavailable(
            "Service area validation is unavailable."
        ) from exc

    try:
        if data.get("type") == "FeatureCollection":
            geometries = [
                shape(feature["geometry"])
                for feature in data["features"]
            ]

        elif data.get("type") == "Feature":
            geometries = [
                shape(data["geometry"])
            ]

        else:
            geometries = [shape(data)]

        if not geometries or any(
            geometry.is_empty
            or not geometry.is_valid
            or geometry.geom_type not in (
                "Polygon",
                "MultiPolygon",
            )
            for geometry in geometries
        ):
            raise ValueError("Invalid service area")

        return tuple(geometries)

    except Exception as exc:
        raise service_unavailable(
            "Service area data is invalid."
        ) from exc

def validate_service_area(lat: float, lon: float):
    geometries = load_service_area()
    from shapely.geometry import Point

    point = Point(lon, lat)
    if not any(geometry.covers(point) for geometry in geometries):
        raise validation_error(
            "Location is outside the supported service area."
        )


# =========================================================
# GET /api/health
# =========================================================

@router.get(
    "/health",
    response_model=HealthResponse,
)
def health():
    components = get_db_components()

    get_session = components[0]
    SQLAlchemyError = components[5]

    from sqlalchemy import text

    try:
        session_generator = get_session()
        session = next(session_generator)

        try:
            session.execute(text("SELECT 1"))

        finally:
            session_generator.close()

    except SQLAlchemyError as exc:
        raise service_unavailable(
            "Database connection is unavailable."
        ) from exc

    get_routing_engine()
    get_places()
    get_environment()
    load_service_area()

    return HealthResponse(
        status="ok",
        db="connected",
        service="safebishkek-backend",
        version="1.2.0",
    )


# =========================================================
# GET /api/places/search
# =========================================================

@router.get(
    "/places/search",
    response_model=PlacesResponse,
)
def search_places(
    q: str = Query(..., alias="query"),
    limit: int = Query(default=10, ge=1, le=50),
):
    query = q.strip().casefold()

    if not 1 <= len(query) <= 100:
        raise validation_error(
            "Search query must contain 1 to 100 characters."
        )

    places = get_places()

    matches = [
        place
        for place in places
        if query in place.name.casefold()
    ]

    matches.sort(
        key=lambda place: (
            not place.name.casefold().startswith(query),
            place.name.casefold(),
            place.id,
        )
    )

    return PlacesResponse(
        items=matches[:limit]
    )


# =========================================================
# GET /api/routes
# =========================================================

@router.get(
    "/routes",
    response_model=RouteResponse,
)
def get_routes(
    from_lat: float = Query(..., ge=-90, le=90),
    from_lon: float = Query(..., ge=-180, le=180),
    to_lat: float = Query(..., ge=-90, le=90),
    to_lon: float = Query(..., ge=-180, le=180),
):
    try:
        query = RouteQuery(
            from_lat=from_lat,
            from_lon=from_lon,
            to_lat=to_lat,
            to_lon=to_lon,
        )

    except ValidationError as exc:
        raise validation_error(
            "Invalid route coordinates."
        ) from exc

    components = get_db_components()

    get_session = components[0]
    HazardRepository = components[1]
    SQLAlchemyError = components[5]

    try:
        session_generator = get_session()
        session = next(session_generator)

        try:
            repository = HazardRepository(session)

            hazards = repository.list_for_routing(
                now=utc_now()
            )

        finally:
            session_generator.close()

    except SQLAlchemyError as exc:
        raise service_unavailable(
            "Routing hazard data is unavailable."
        ) from exc

    engine = get_routing_engine()

    result = engine.compare_routes(
        query.from_lat,
        query.from_lon,
        query.to_lat,
        query.to_lon,
        hazards=hazards,
    )

    return RouteResponse.model_validate(result)


# =========================================================
# GET /api/hazards
# =========================================================

@router.get(
    "/hazards",
    response_model=HazardsResponse,
)
def get_hazards(
    category: HazardCategory | None = Query(default=None),
    status: str | None = Query(default=None),
):
    if status is not None and status != "approved":
        raise ApiError(
            status_code=403,
            code="FORBIDDEN",
            message="Only approved hazards are publicly available.",
        )

    components = get_db_components()

    get_session = components[0]
    HazardRepository = components[1]
    SQLAlchemyError = components[5]

    try:
        session_generator = get_session()
        session = next(session_generator)

        try:
            repository = HazardRepository(session)

            items = repository.list_public(
                category=category,
                now=utc_now(),
                include_demo=False,
            )

        finally:
            session_generator.close()

    except SQLAlchemyError as exc:
        raise service_unavailable(
            "Hazard data is unavailable."
        ) from exc

    return HazardsResponse(items=items)


# =========================================================
# POST /api/hazards
# =========================================================

@router.post(
    "/hazards",
    response_model=Hazard,
    status_code=201,
)
def create_hazard(
    payload: HazardCreate,
    request: Request,
):
    validate_service_area(
        payload.location.lat,
        payload.location.lon,
    )

    components = get_db_components()

    get_session = components[0]
    HazardRepository = components[1]
    DuplicateHazardError = components[2]
    SQLAlchemyError = components[5]

    check_rate_limit(request)

    try:
        session_generator = get_session()
        session = next(session_generator)

        try:
            with session.begin():
                repository = HazardRepository(session)

                hazard = repository.create_pending(
                    payload,
                    now=utc_now(),
                    duplicate_radius_m=(
                        settings.duplicate_radius_m
                    ),
                    duplicate_window_minutes=(
                        settings.duplicate_window_min
                    ),
                )

        finally:
            session_generator.close()

    except DuplicateHazardError as exc:
        raise ApiError(
            status_code=409,
            code="DUPLICATE_HAZARD",
            message="A similar hazard already exists nearby.",
        ) from exc

    except SQLAlchemyError as exc:
        raise service_unavailable(
            "Hazard could not be saved."
        ) from exc

    return hazard


# =========================================================
# GET /api/moderation/hazards
# =========================================================

@router.get(
    "/moderation/hazards",
    response_model=HazardsResponse,
)
def get_moderation_hazards(
    status: HazardStatus = Query(
        default=HazardStatus.pending
    ),
    authorization: str | None = Header(default=None),
):
    require_moderator(authorization)

    components = get_db_components()

    get_session = components[0]
    HazardRepository = components[1]
    SQLAlchemyError = components[5]

    try:
        session_generator = get_session()
        session = next(session_generator)

        try:
            repository = HazardRepository(session)

            items = repository.list_moderation(
                status=status
            )

        finally:
            session_generator.close()

    except SQLAlchemyError as exc:
        raise service_unavailable(
            "Moderation data is unavailable."
        ) from exc

    return HazardsResponse(items=items)


# =========================================================
# PATCH /api/hazards/{id}/moderate
# =========================================================

@router.patch(
    "/hazards/{id}/moderate",
    response_model=HazardModerationResponse,
)
def moderate_hazard(
    id: UUID,
    payload: HazardModerationUpdate,
    authorization: str | None = Header(default=None),
):
    require_moderator(authorization)

    now = utc_now()

    if (
        payload.expires_at is not None
        and payload.expires_at <= now
    ):
        raise validation_error(
            "Expiration time must be in the future."
        )

    components = get_db_components()

    get_session = components[0]
    HazardRepository = components[1]
    HazardNotFoundError = components[3]
    InvalidModerationTransitionError = components[4]
    SQLAlchemyError = components[5]

    try:
        session_generator = get_session()
        session = next(session_generator)

        try:
            with session.begin():
                repository = HazardRepository(session)

                hazard, newly_approved = repository.moderate(
                    id,
                    payload,
                    actor="moderator",
                    now=now,
                )

        finally:
            session_generator.close()

    except HazardNotFoundError as exc:
        raise ApiError(
            status_code=404,
            code="NOT_FOUND",
            message="Hazard was not found.",
        ) from exc

    except InvalidModerationTransitionError as exc:
        raise ApiError(
            status_code=409,
            code="INVALID_STATUS_TRANSITION",
            message="Invalid hazard status transition.",
        ) from exc

    except ValueError as exc:
        raise validation_error(
            "Invalid moderation parameters."
        ) from exc

    except SQLAlchemyError as exc:
        raise service_unavailable(
            "Moderation changes could not be saved."
        ) from exc

    routing_data_updated = (
        newly_approved
        and hazard.status == HazardStatus.approved
        and hazard.source != HazardSource.demo
        and (
            hazard.expires_at is None
            or hazard.expires_at > utc_now()
        )
    )

    return HazardModerationResponse(
        hazard=hazard,
        routing_data_updated=routing_data_updated,
    )


# =========================================================
# GET /api/environment
# =========================================================

def parse_environment_time(value):
    if value is None:
        return None

    if not isinstance(value, str):
        raise ValueError("Invalid environment timestamp")

    parsed = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include timezone")

    return parsed


@router.get(
    "/environment",
    response_model=EnvironmentResponse,
    response_model_exclude_unset=True,
)
def get_environment():
    data = load_json(settings.environment_path)

    if not isinstance(data, dict):
        raise service_unavailable(
            "Environment data has an invalid structure."
        )

    records = data.get("records")

    if not isinstance(records, list):
        raise service_unavailable(
            "Environment records are unavailable."
        )

    try:
        weather = next(
            (
                item for item in records
                if item.get("kind") == "weather"
            ),
            {},
        )

        air = next(
            (
                item for item in records
                if item.get("kind") == "air_pm25"
            ),
            {},
        )

        temperature = weather.get("temperature_c")
        pm25 = air.get("air_quality_pm25")
        pm10 = air.get("air_quality_pm10")

        if all(
            value is None
            for value in (temperature, pm25, pm10)
        ):
            raise service_unavailable(
                "Environment measurements are unavailable."
            )

        weather_time = parse_environment_time(
            weather.get("valid_at")
        )

        air_time = parse_environment_time(
            air.get("valid_at")
        )

        valid_at = (
            weather_time
            if weather_time == air_time
            else None
        )

        sources = sorted({
            item["source"]
            for item in (weather, air)
            if item.get("source")
        })

        data_types = {
            item["data_type"]
            for item in (weather, air)
            if item.get("data_type")
        }

        limitations = data.get("limitations", [])

        if not isinstance(limitations, list):
            raise ValueError("Invalid limitations")

        limitations = list(limitations)

        limitations.append(
            "Stored data snapshot, not live street measurements."
        )

        if not weather or not air:
            limitations.append(
                "Some environmental data is unavailable."
            )

        result = {
            "temperature_c": temperature,
            "pm25": pm25,
            "pm10": pm10,
            "valid_at": valid_at,
            "source": ", ".join(sources) or "unknown",
            "data_type": (
                next(iter(data_types))
                if len(data_types) == 1
                else "mixed" if data_types else "unknown"
            ),
            "limitations": list(
                dict.fromkeys(limitations)
            ),
        }

        if weather_time != air_time:
            result["weather_valid_at"] = weather_time
            result["air_quality_valid_at"] = air_time

        return EnvironmentResponse.model_validate(result)

    except (
        ValidationError,
        ValueError,
        TypeError,
        AttributeError,
    ) as exc:
        raise service_unavailable(
            "Environment data contains invalid records."
        ) from exc
