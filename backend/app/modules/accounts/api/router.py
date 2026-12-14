from fastapi import APIRouter, Depends, Request, Response

from app.modules.accounts.api.dependencies import (
    get_auth_rate_limiter,
    get_authentication_service,
)
from app.modules.accounts.api.schemas import AuthResponse, LoginRequest, RegisterRequest
from app.modules.accounts.application.authentication_service import AuthenticationService
from app.modules.accounts.domain.policies import normalizar_correo
from app.shared.config import settings
from app.shared.schemas import ErrorResponse
from app.shared.rate_limit import ProcessRateLimiter

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=201,
    responses={
        201: {
            "headers": {
                "Cache-Control": {
                    "description": "Evita guardar credenciales en cachés.",
                    "schema": {"type": "string", "const": "no-store"},
                }
            }
        },
        409: {"model": ErrorResponse, "description": "El correo ya está registrado."},
        422: {"model": ErrorResponse, "description": "La solicitud no cumple el contrato."},
        429: {
            "model": ErrorResponse,
            "description": "Se excedió un límite de solicitudes.",
            "headers": {
                "Retry-After": {
                    "description": "Segundos antes de reintentar.",
                    "schema": {"type": "integer", "minimum": 1},
                }
            },
        },
        500: {"model": ErrorResponse, "description": "No está desplegada la versión de términos configurada."},
    },
)
def registrar_cuenta(
    body: RegisterRequest,
    request: Request,
    response: Response,
    service: AuthenticationService = Depends(get_authentication_service),
    limitador: ProcessRateLimiter = Depends(get_auth_rate_limiter),
):
    cliente = request.client.host if request.client is not None else "desconocido"
    limitador.verificar(
        "registro-ip",
        cliente,
        limite=settings.auth_register_limit,
        ventana_segundos=settings.auth_register_window_seconds,
    )
    limitador.verificar(
        "registro-correo",
        normalizar_correo(body.email),
        limite=settings.auth_register_limit,
        ventana_segundos=settings.auth_register_window_seconds,
    )
    resultado = service.registrar(
        correo=body.email,
        contrasena=body.password,
        nombre=body.name,
        version_terminos=body.terms_version,
    )
    response.headers["Cache-Control"] = "no-store"
    return AuthResponse.desde_cuenta_autenticada(resultado)


@router.post(
    "/login",
    response_model=AuthResponse,
    responses={
        200: {
            "headers": {
                "Cache-Control": {
                    "description": "Evita guardar credenciales en cachés.",
                    "schema": {"type": "string", "const": "no-store"},
                }
            }
        },
        401: {"model": ErrorResponse, "description": "Credenciales inválidas."},
        422: {"model": ErrorResponse, "description": "La solicitud no cumple el contrato."},
        429: {
            "model": ErrorResponse,
            "description": "Se excedió un límite de solicitudes.",
            "headers": {
                "Retry-After": {
                    "description": "Segundos antes de reintentar.",
                    "schema": {"type": "integer", "minimum": 1},
                }
            },
        },
    },
)
def iniciar_sesion(
    body: LoginRequest,
    request: Request,
    response: Response,
    service: AuthenticationService = Depends(get_authentication_service),
    limitador: ProcessRateLimiter = Depends(get_auth_rate_limiter),
):
    cliente = request.client.host if request.client is not None else "desconocido"
    limitador.verificar(
        "inicio-ip",
        cliente,
        limite=settings.auth_login_limit,
        ventana_segundos=settings.auth_login_window_seconds,
    )
    limitador.verificar(
        "inicio-correo",
        normalizar_correo(body.email),
        limite=settings.auth_login_limit,
        ventana_segundos=settings.auth_login_window_seconds,
    )
    resultado = service.iniciar_sesion(body.email, body.password)
    response.headers["Cache-Control"] = "no-store"
    return AuthResponse.desde_cuenta_autenticada(resultado)
