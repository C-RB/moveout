import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.modules.usage.api.dependencies import get_coverage_service, obtener_historial_uso
from app.modules.usage.api.schemas import CoverageEventIn, FiltrosHistorialUso, HistorialUsoOut, UsageEventOut
from app.modules.usage.application.coverage_service import CoverageService
from app.modules.usage.application.historial_uso import HistorialUso
from app.shared.auth import current_user_id
from app.shared.errors import ApiError
from app.shared.schemas import AckOut, AckResponse, PaginationOut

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
