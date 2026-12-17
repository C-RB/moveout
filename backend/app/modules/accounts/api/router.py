from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response

from app.modules.accounts.api.dependencies import (
    get_auth_rate_limiter,
    get_authentication_service,
    get_password_reset_service,
    get_session_service,
)
from app.modules.accounts.api.schemas import (
    AuthResponse,
    ForgotPasswordData,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenPairResponse,
)
from app.modules.accounts.application.authentication_service import AuthenticationService
from app.modules.accounts.application.password_reset_service import PasswordResetService
from app.modules.accounts.application.session_service import SessionService
from app.modules.accounts.domain.policies import normalizar_correo
from app.modules.accounts.domain.security import hash_opaque_token
from app.shared.config import settings
from app.shared.schemas import ErrorResponse
from app.shared.rate_limit import ProcessRateLimiter

router = APIRouter(
    prefix="/auth", tags=["Autenticación"],
    responses={500: {"model": ErrorResponse, "description": "Error interno del servidor."}},
)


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
        500: {"model": ErrorResponse, "description": "Error interno o versión de términos no disponible."},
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


@router.post(
    "/refresh",
    response_model=TokenPairResponse,
    responses={
        200: {"headers": {"Cache-Control": {"schema": {"type": "string", "const": "no-store"}}}},
        401: {"model": ErrorResponse, "description": "El refresh token es inválido, venció o fue reutilizado."},
        422: {"model": ErrorResponse, "description": "La solicitud no cumple el contrato."},
        429: {
            "model": ErrorResponse,
            "description": "Se excedió un límite de solicitudes.",
            "headers": {"Retry-After": {"schema": {"type": "integer", "minimum": 1}}},
        },
    },
)
def renovar_sesion(
    body: RefreshRequest,
    request: Request,
    response: Response,
    service: SessionService = Depends(get_session_service),
    limitador: ProcessRateLimiter = Depends(get_auth_rate_limiter),
):
    cliente = request.client.host if request.client is not None else "desconocido"
    limitador.verificar(
        "renovacion-ip",
        cliente,
        limite=settings.auth_refresh_limit,
        ventana_segundos=settings.auth_refresh_window_seconds,
    )
    limitador.verificar(
        "renovacion-token",
        hash_opaque_token(body.refresh_token),
        limite=settings.auth_refresh_limit,
        ventana_segundos=settings.auth_refresh_window_seconds,
    )
    credenciales = service.renovar(body.refresh_token)
    response.headers["Cache-Control"] = "no-store"
    return TokenPairResponse.desde_credenciales(credenciales)


@router.post(
    "/logout",
    status_code=204,
    responses={
        204: {"description": "La familia de sesión se revocó o ya estaba revocada."},
        401: {"model": ErrorResponse, "description": "El refresh token no existe."},
        422: {"model": ErrorResponse, "description": "La solicitud no cumple el contrato."},
        429: {
            "model": ErrorResponse,
            "description": "Se excedió un límite de solicitudes.",
            "headers": {"Retry-After": {"schema": {"type": "integer", "minimum": 1}}},
        },
    },
)
def cerrar_sesion(
    body: LogoutRequest,
    request: Request,
    service: SessionService = Depends(get_session_service),
    limitador: ProcessRateLimiter = Depends(get_auth_rate_limiter),
):
    cliente = request.client.host if request.client is not None else "desconocido"
    limitador.verificar(
        "cierre-ip",
        cliente,
        limite=settings.auth_logout_limit,
        ventana_segundos=settings.auth_logout_window_seconds,
    )
    limitador.verificar(
        "cierre-token",
        hash_opaque_token(body.refresh_token),
        limite=settings.auth_logout_limit,
        ventana_segundos=settings.auth_logout_window_seconds,
    )
    service.cerrar_sesion(body.refresh_token)
    return Response(status_code=204)


@router.post(
    "/password/forgot",
    response_model=ForgotPasswordResponse,
    status_code=202,
    responses={
        202: {"headers": {"Cache-Control": {"schema": {"type": "string", "const": "no-store"}}}},
        422: {"model": ErrorResponse, "description": "La solicitud no cumple el contrato."},
        429: {
            "model": ErrorResponse,
            "description": "Se excedió un límite de solicitudes.",
            "headers": {"Retry-After": {"schema": {"type": "integer", "minimum": 1}}},
        },
        503: {"model": ErrorResponse, "description": "El servicio de correo no está configurado."},
    },
)
def solicitar_restablecimiento(
    body: ForgotPasswordRequest,
    request: Request,
    response: Response,
    tareas: BackgroundTasks,
    service: PasswordResetService = Depends(get_password_reset_service),
    limitador: ProcessRateLimiter = Depends(get_auth_rate_limiter),
):
    cliente = request.client.host if request.client is not None else "desconocido"
    limitador.verificar(
        "recuperacion-ip",
        cliente,
        limite=settings.auth_password_forgot_limit,
        ventana_segundos=settings.auth_password_forgot_window_seconds,
    )
    limitador.verificar(
        "recuperacion-correo",
        normalizar_correo(body.email),
        limite=settings.auth_password_forgot_limit,
        ventana_segundos=settings.auth_password_forgot_window_seconds,
    )
    solicitud = service.solicitar(body.email)
    if solicitud is not None:
        tareas.add_task(service.enviar_correo, solicitud)
    response.headers["Cache-Control"] = "no-store"
    return ForgotPasswordResponse(data=ForgotPasswordData(status="REQUEST_ACCEPTED"))


@router.post(
    "/password/reset",
    status_code=204,
    responses={
        204: {"description": "La contraseña cambió y todas las sesiones se revocaron."},
        422: {"model": ErrorResponse, "description": "La contraseña no cumple la política o el token es inválido, vencido o usado."},
        429: {
            "model": ErrorResponse,
            "description": "Se excedió un límite de solicitudes.",
            "headers": {"Retry-After": {"schema": {"type": "integer", "minimum": 1}}},
        },
    },
)
def restablecer_contrasena(
    body: ResetPasswordRequest,
    request: Request,
    service: PasswordResetService = Depends(get_password_reset_service),
    limitador: ProcessRateLimiter = Depends(get_auth_rate_limiter),
):
    cliente = request.client.host if request.client is not None else "desconocido"
    limitador.verificar(
        "restablecimiento-ip",
        cliente,
        limite=settings.auth_password_reset_limit,
        ventana_segundos=settings.auth_password_reset_window_seconds,
    )
    limitador.verificar(
        "restablecimiento-token",
        hash_opaque_token(body.reset_token),
        limite=settings.auth_password_reset_limit,
        ventana_segundos=settings.auth_password_reset_window_seconds,
    )
    service.restablecer(body.reset_token, body.password)
    return Response(status_code=204)
