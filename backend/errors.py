
from __future__ import annotations

import logging
import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from starlette.exceptions import HTTPException
from starlette.middleware.base import (
    BaseHTTPMiddleware,
    RequestResponseEndpoint,
)
from starlette.responses import Response


# ==========================================
# ЛОГИРОВАНИЕ
# ==========================================

logger = logging.getLogger("safebishkek.errors")


# ==========================================
# КОДЫ ОШИБОК API CONTRACT V1.2
# ==========================================

ERROR_STATUS_CODES = {
    "VALIDATION_ERROR": 400,
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "ROUTE_NOT_FOUND": 404,
    "DUPLICATE_HAZARD": 409,
    "INVALID_STATUS_TRANSITION": 409,
    "OUT_OF_GRAPH_COVERAGE": 422,
    "RATE_LIMIT_EXCEEDED": 429,
    "INTERNAL_ERROR": 500,
    "SERVICE_UNAVAILABLE": 503,
}


# ==========================================
# СОБСТВЕННЫЙ КЛАСС ОШИБОК API
# ==========================================

class ApiError(Exception):

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:

        expected_status = ERROR_STATUS_CODES.get(code)

        if (
            expected_status is not None
            and expected_status != status_code
        ):
            raise ValueError(
                f"Код {code} требует HTTP {expected_status}"
            )

        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details

        super().__init__(message)


# ==========================================
# REQUEST ID
# ==========================================

def get_request_id(request: Request) -> str:

    request_id = getattr(
        request.state,
        "request_id",
        None,
    )

    if isinstance(request_id, str) and request_id:
        return request_id

    generated = f"req_{uuid.uuid4().hex}"

    request.state.request_id = generated

    return generated


# ==========================================
# REQUEST ID MIDDLEWARE
# ==========================================

class RequestIdMiddleware(BaseHTTPMiddleware):

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:

        request_id = get_request_id(request)

        response = await call_next(request)

        response.headers["X-Request-Id"] = request_id

        return response


# ==========================================
# ЕДИНЫЙ ФОРМАТ JSON-ОШИБОК
# ==========================================

def _build_error_response(
    *,
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:

    request_id = get_request_id(request)

    payload = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": request_id,
        }
    }

    response_headers = dict(headers or {})

    response_headers["X-Request-Id"] = request_id

    if status_code == 401:
        response_headers.setdefault(
            "WWW-Authenticate",
            "Bearer",
        )

    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(payload),
        headers=response_headers,
    )


# ==========================================
# СТАНДАРТНЫЕ HTTP-КОДЫ
# ==========================================

def _http_status_to_code(status_code: int) -> str:

    mapping = {
        400: "VALIDATION_ERROR",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        408: "REQUEST_TIMEOUT",
        409: "CONFLICT",
        413: "PAYLOAD_TOO_LARGE",
        415: "UNSUPPORTED_MEDIA_TYPE",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMIT_EXCEEDED",
        500: "INTERNAL_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE",
        504: "GATEWAY_TIMEOUT",
    }

    if status_code in mapping:
        return mapping[status_code]

    if status_code >= 500:
        return "INTERNAL_ERROR"

    return "HTTP_ERROR"


# ==========================================
# РЕГИСТРАЦИЯ ОБРАБОТЧИКОВ
# ==========================================

def register_error_handlers(app: FastAPI) -> None:

    app.add_middleware(RequestIdMiddleware)

    # ======================================
    # СОБСТВЕННЫЕ ОШИБКИ API
    # ======================================

    @app.exception_handler(ApiError)
    async def api_error_handler(
        request: Request,
        exc: ApiError,
    ) -> JSONResponse:

        message = exc.message
        details = exc.details

        if exc.status_code >= 500:

            logger.error(
                "API error | request_id=%s | code=%s",
                get_request_id(request),
                exc.code,
            )

            message = (
                "Сервис временно недоступен"
                if exc.status_code == 503
                else "Внутренняя ошибка сервера"
            )

            details = None

        return _build_error_response(
            request=request,
            status_code=exc.status_code,
            code=exc.code,
            message=message,
            details=details,
        )

    # ======================================
    # ОШИБКИ ВАЛИДАЦИИ PYDANTIC
    # ======================================

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:

        validation_errors = []

        for error in exc.errors():

            location = error.get("loc", [])

            meaningful_location = [
                str(part)
                for part in location
                if str(part) not in {
                    "query",
                    "body",
                    "path",
                    "header",
                    "cookie",
                }
            ]

            field = ".".join(meaningful_location)

            validation_errors.append({
                "field": field or None,
                "message": "Некорректное значение",
                "type": error.get(
                    "type",
                    "validation_error",
                ),
            })

        first_field = (
            validation_errors[0]["field"]
            if validation_errors
            else None
        )

        return _build_error_response(
            request=request,
            status_code=400,
            code="VALIDATION_ERROR",
            message="Некорректные параметры запроса",
            details={
                "field": first_field,
                "errors": validation_errors,
            },
        )

    # ======================================
    # СТАНДАРТНЫЕ HTTP-ОШИБКИ
    # ======================================

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request,
        exc: HTTPException,
    ) -> JSONResponse:

        status_code = exc.status_code

        if status_code == 422:
            status_code = 400

        code = _http_status_to_code(status_code)

        message = (
            exc.detail
            if isinstance(exc.detail, str)
            else "Ошибка обработки запроса"
        )

        details = None

        if isinstance(exc.detail, dict):
            details = exc.detail

        elif isinstance(exc.detail, list):
            details = {
                "errors": exc.detail,
            }

        if status_code >= 500:

            logger.error(
                "HTTP error | request_id=%s | status=%s",
                get_request_id(request),
                status_code,
            )

            message = (
                "Сервис временно недоступен"
                if status_code == 503
                else "Внутренняя ошибка сервера"
            )

            details = None

        return _build_error_response(
            request=request,
            status_code=status_code,
            code=code,
            message=message,
            details=details,
            headers=dict(exc.headers or {}),
        )

    # ======================================
    # НЕПРЕДВИДЕННЫЕ ОШИБКИ СЕРВЕРА
    # ======================================

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:

        request_id = get_request_id(request)

        logger.error(
            "Unhandled exception | "
            "request_id=%s | method=%s | path=%s",
            request_id,
            request.method,
            request.url.path,
            exc_info=(
                type(exc),
                exc,
                exc.__traceback__,
            ),
        )

        return _build_error_response(
            request=request,
            status_code=500,
            code="INTERNAL_ERROR",
            message="Внутренняя ошибка сервера",
            details=None,
        )
