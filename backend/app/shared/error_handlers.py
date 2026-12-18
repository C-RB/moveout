import logging
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.shared.errors import ApiError

logger = logging.getLogger(__name__)

DEFAULT_MESSAGES = {
    401: "No autenticado",
    429: "Demasiadas solicitudes",
    422: "Revise los campos indicados",
    500: "Error interno del servidor",
}
FALLBACK_MESSAGE = "No se puede completar la operación"
MESSAGES_BY_CODE = {
    "POSTPONE_LIMIT_REACHED": "No se permiten más aplazamientos",
    "INVALID_JSON": "El cuerpo JSON no se puede interpretar",
    "INVALID_QUERY": "Los parámetros de consulta no son válidos",
}
HTTP_ERROR_CODES = {401: "UNAUTHENTICATED", 404: "RESOURCE_NOT_FOUND", 429: "RATE_LIMITED"}


def _error_response(
    request: Request,
    status: int,
    code: str,
    details: list,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    error = {
        "code": code,
        "message": MESSAGES_BY_CODE.get(code, DEFAULT_MESSAGES.get(status, FALLBACK_MESSAGE)),
        "details": details,
        "request_id": request.headers.get("x-request-id") or f"req_{uuid.uuid4().hex[:12]}",
    }
    return JSONResponse({"error": error}, status, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError):
        return _error_response(request, exc.status, exc.code, exc.details, exc.headers)

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, exc: HTTPException):
        code = HTTP_ERROR_CODES.get(exc.status_code, "ERROR")
        return _error_response(request, exc.status_code, code, [], exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(part) for part in error["loc"]), "issue": error["type"]}
            for error in exc.errors()
        ]
        return _error_response(request, 422, "VALIDATION_ERROR", details)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.error("Error no controlado: tipo=%s", type(exc).__name__)
        return _error_response(request, 500, "INTERNAL_ERROR", [])
