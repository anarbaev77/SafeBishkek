from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from config import settings
from errors import register_error_handlers
from router import router
from schemas import ErrorResponse


# =========================================================
# OpenAPI configuration
# =========================================================

def configure_openapi(app: FastAPI):

    def custom_openapi():

        if app.openapi_schema:
            return app.openapi_schema

        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )

        components = schema.setdefault("components", {})
        schemas = components.setdefault("schemas", {})

        error_schema = ErrorResponse.model_json_schema(
            ref_template="#/components/schemas/{model}"
        )

        definitions = error_schema.pop("$defs", {})

        schemas.update(definitions)
        schemas["ErrorResponse"] = error_schema

        security_schemes = components.setdefault(
            "securitySchemes",
            {},
        )

        security_schemes["ModeratorBearer"] = {
            "type": "http",
            "scheme": "bearer",
            "description": "Moderator access token",
        }

        error_descriptions = {
            "400": "Validation error",
            "401": "Unauthorized",
            "403": "Forbidden",
            "404": "Not found",
            "409": "Conflict",
            "422": "Outside graph coverage",
            "429": "Rate limit exceeded",
            "500": "Internal server error",
            "503": "Service unavailable",
        }

        endpoint_errors = {
            ("GET", "/api/health"): [
                "500", "503"
            ],
            ("GET", "/api/places/search"): [
                "400", "500", "503"
            ],
            ("GET", "/api/routes"): [
                "400", "404", "422", "500", "503"
            ],
            ("GET", "/api/hazards"): [
                "400", "403", "500", "503"
            ],
            ("POST", "/api/hazards"): [
                "400", "409", "429", "500", "503"
            ],
            ("GET", "/api/moderation/hazards"): [
                "400", "401", "500", "503"
            ],
            ("PATCH", "/api/hazards/{id}/moderate"): [
                "400", "401", "404", "409", "500", "503"
            ],
            ("GET", "/api/environment"): [
                "500", "503"
            ],
        }

        protected_endpoints = {
            ("GET", "/api/moderation/hazards"),
            ("PATCH", "/api/hazards/{id}/moderate"),
        }

        for path, path_item in schema.get("paths", {}).items():

            for method, operation in path_item.items():

                if method.upper() not in {
                    "GET", "POST", "PATCH",
                    "PUT", "DELETE", "OPTIONS",
                }:
                    continue

                endpoint = (method.upper(), path)

                responses = operation.setdefault(
                    "responses",
                    {},
                )

                # FastAPI validation errors are handled as HTTP 400.
                responses.pop("422", None)

                for status_code in endpoint_errors.get(
                    endpoint,
                    [],
                ):

                    responses[status_code] = {
                        "description": error_descriptions[
                            status_code
                        ],
                        "content": {
                            "application/json": {
                                "schema": {
                                    "$ref": (
                                        "#/components/schemas/"
                                        "ErrorResponse"
                                    )
                                }
                            }
                        },
                    }

                if endpoint in protected_endpoints:

                    operation["security"] = [
                        {"ModeratorBearer": []}
                    ]

                    operation["parameters"] = [
                        parameter
                        for parameter in operation.get(
                            "parameters",
                            [],
                        )
                        if not (
                            parameter.get("in") == "header"
                            and parameter.get(
                                "name", ""
                            ).lower() == "authorization"
                        )
                    ]

        app.openapi_schema = schema

        return app.openapi_schema

    app.openapi = custom_openapi


# =========================================================
# Application factory
# =========================================================

def create_app() -> FastAPI:

    app = FastAPI(
        title="SafeBishkek API",
        version=settings.service_version,
        description=(
            "SafeBishkek Backend API v1.2. "
            "Pedestrian routing, hazard reporting, "
            "moderation and environmental data."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # Unified error handling
    register_error_handlers(app)

    # API endpoints
    app.include_router(router)

    # CORS configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=[
            "GET",
            "POST",
            "PATCH",
            "PUT",
            "DELETE",
            "OPTIONS",
        ],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Request-Id",
        ],
        expose_headers=[
            "X-Request-Id",
        ],
        max_age=600,
    )

    # API Contract v1.2 documentation
    configure_openapi(app)

    return app


# =========================================================
# ASGI application
# =========================================================

app = create_app()