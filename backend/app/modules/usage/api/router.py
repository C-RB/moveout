import re
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.modules.usage.api.dependencies import (
    get_coverage_service,
    obtener_historial_uso,
    obtener_promedios_semanales,
    obtener_sincronizacion_uso,
)
from app.modules.usage.api.lote_schemas import LoteUsoIn, LoteUsoOut, ResultadosUsoOut, ResultadoUsoOut, leer_lote_uso
from app.modules.usage.api.schemas import (
    MAX_PACKAGE_LENGTH,
    PATRON_PAQUETE_ANDROID,
    CoverageEventIn,
    FiltrosHistorialUso,
    HistorialUsoOut,
    PromedioAplicacionOut,
    PromediosSemanalesDataOut,
    PromediosSemanalesResponse,
    UsageEventOut,
)
from app.modules.usage.application.coverage_service import CoverageService
from app.modules.usage.application.historial_uso import HistorialUso
from app.modules.usage.application.promedios_semanales import PromediosSemanales
from app.modules.usage.application.sincronizar_uso import SincronizarUso
from app.modules.usage.domain.entities import EventoUso, ResultadoUso
from app.shared.auth import current_user_id
from app.shared.errors import ApiError
from app.shared.schemas import AckOut, AckResponse, ErrorResponse, PaginationOut

router = APIRouter()


@router.post("/usage-coverage/events", response_model=AckResponse)
def register_coverage_event(
    body: CoverageEventIn,
    user_id: uuid.UUID = Depends(current_user_id),
    service: CoverageService = Depends(get_coverage_service),
):
    ack = service.register(body.to_event(user_id))
    return AckResponse(data=AckOut.from_acknowledgement(ack))


@router.get(
    "/usage-events",
    response_model=HistorialUsoOut,
    response_model_exclude_unset=True,
    description=(
        "El intervalo [from,to) se aplica a `session_started_at`. "
        "Una sesión iniciada antes de `from` queda excluida aunque termine dentro del intervalo."
    ),
)
def listar_eventos_uso(
    solicitud: Request,
    filtros: Annotated[FiltrosHistorialUso, Query()],
    usuario_id: uuid.UUID = Depends(current_user_id),
    historial: HistorialUso = Depends(obtener_historial_uso),
) -> HistorialUsoOut:
    # FastAPI 0.115.6 descarta los nombres internos de campos con alias antes de validarlos.
    permitidos = {campo.alias or nombre for nombre, campo in FiltrosHistorialUso.model_fields.items()}
    desconocidos = set(solicitud.query_params) - permitidos
    if desconocidos:
        raise ApiError(422, "VALIDATION_ERROR", [
            {"field": f"query.{nombre}", "issue": "extra_forbidden"} for nombre in sorted(desconocidos)
        ])

    eventos, siguiente = historial.listar(
        usuario_id, filtros.desde, filtros.hasta, filtros.app_package, filtros.cursor, filtros.limit,
    )
    return HistorialUsoOut(
        data=[UsageEventOut.desde_evento(evento) for evento in eventos],
        pagination=PaginationOut.after(siguiente),
    )


_paquete_android = re.compile(PATRON_PAQUETE_ANDROID)


@router.get(
    "/usage/weekly-averages",
    response_model=PromediosSemanalesResponse,
    response_model_by_alias=True,
    responses={
        400: {"model": ErrorResponse, "description": "INVALID_QUERY"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED"},
        422: {"model": ErrorResponse, "description": "VALIDATION_ERROR"},
        500: {"model": ErrorResponse, "description": "INTERNAL_ERROR"},
    },
)
def listar_promedios_semanales(
    solicitud: Request,
    app_package: Annotated[list[str], Query(
        description=(
            "Identificador de aplicación de Android o paquete del sistema `android`, "
            "opcional y repetible. Un valor inválido responde 400 INVALID_QUERY."
        ),
        json_schema_extra={
            "items": {
                "type": "string",
                "pattern": PATRON_PAQUETE_ANDROID,
                "maxLength": MAX_PACKAGE_LENGTH,
            },
        },
    )] = [],
    usuario_id: uuid.UUID = Depends(current_user_id),
    servicio: PromediosSemanales = Depends(obtener_promedios_semanales),
) -> PromediosSemanalesResponse:
    permitidos = {"app_package"}
    desconocidos = set(solicitud.query_params) - permitidos
    if desconocidos:
        raise ApiError(422, "VALIDATION_ERROR", [
            {"field": f"query.{nombre}", "issue": "extra_forbidden"} for nombre in sorted(desconocidos)
        ])
    if app_package and any(
        not _paquete_android.fullmatch(paquete) or len(paquete) > MAX_PACKAGE_LENGTH
        for paquete in app_package
    ):
        raise ApiError(400, "INVALID_QUERY", [{"field": "app_package", "issue": "invalid"}])
    filtro = sorted(set(app_package)) if app_package else None
    resultado = servicio.calcular(usuario_id, filtro)
    return PromediosSemanalesResponse(data=PromediosSemanalesDataOut(
        from_=resultado.desde,
        to=resultado.hasta,
        apps=[
            PromedioAplicacionOut(
                app_package=app.app_package,
                average_daily_seconds=float(app.average_daily_seconds),
                observed_days=app.observed_days,
                coverage=app.coverage,
            )
            for app in resultado.apps
        ],
    ))


_esquema_lote = LoteUsoIn.model_json_schema()
_esquema_lote["properties"]["events"]["items"] = _esquema_lote.pop("$defs")["EventoUsoIn"]


@router.post(
    "/usage-events/batch",
    response_model=LoteUsoOut,
    response_model_exclude_unset=True,
    responses={
        400: {"model": ErrorResponse, "description": "INVALID_JSON"},
        401: {"model": ErrorResponse, "description": "UNAUTHENTICATED"},
        409: {"model": ErrorResponse, "description": "Reservado para conflictos de lote"},
        422: {"model": ErrorResponse, "description": "Lote inválido o UUID no correlacionable"},
        500: {"model": ErrorResponse, "description": "INTERNAL_ERROR"},
    },
    openapi_extra={"requestBody": {"required": True, "content": {"application/json": {"schema": _esquema_lote}}}},
)
def sincronizar_eventos_uso(
    usuario: Annotated[uuid.UUID, Depends(current_user_id)],
    entradas: Annotated[list[EventoUso | ResultadoUso], Depends(leer_lote_uso)],
    servicio: Annotated[SincronizarUso, Depends(obtener_sincronizacion_uso)],
) -> LoteUsoOut:
    resultados = servicio.ejecutar(usuario, entradas)
    return LoteUsoOut(data=ResultadosUsoOut(results=[ResultadoUsoOut.desde_resultado(r) for r in resultados]))
