import re
import uuid
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, Request
from pydantic import BeforeValidator

from app.modules.interventions.api.dependencies import obtener_consultas, obtener_registro
from app.modules.interventions.api.schemas import (
    ErrorResponse, InterventionEventIn, InterventionEventOut, InterventionEventResponse,
    InterventionListOut, InterventionOut, InterventionResponse, UUIDContrato,
)
from app.modules.interventions.application.consultar import ConsultarIntervenciones
from app.modules.interventions.application.registrar import RegistrarEvento
from app.modules.interventions.domain.entities import InterventionEvent, InterventionState
from app.shared.auth import current_user_id
from app.shared.errors import ApiError
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.shared.schemas import AckOut, Instant, PaginationOut

router = APIRouter(prefix="/interventions")
ERRORES = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED"},
    422: {"model": ErrorResponse, "description": "VALIDATION_ERROR"},
    500: {"model": ErrorResponse, "description": "INTERNAL_ERROR"},
}


def _validar_query(solicitud: Request, permitidos: set[str]) -> None:
    problemas = [
        {"field": f"query.{nombre}", "issue": "extra_forbidden" if nombre not in permitidos else "duplicate"}
        for nombre in sorted(solicitud.query_params)
        if nombre not in permitidos or len(solicitud.query_params.getlist(nombre)) != 1
    ]
    if problemas:
        raise ApiError(422, "VALIDATION_ERROR", problemas)


def _validar_entero(valor: object) -> object:
    if isinstance(valor, str) and not re.fullmatch(r"[+-]?[0-9]+", valor):
        raise ValueError("El límite debe ser un entero sin decimales")
    return valor


@router.get(
    "",
    response_model=InterventionListOut,
    responses={**ERRORES, 400: {"model": ErrorResponse, "description": "INVALID_CURSOR"}},
    description=(
        "Lista las intervenciones propias creadas en [from,to) por fecha de creación y UUID descendentes. "
        "Para continuar, reenvía next_cursor con los mismos filtros. La última página devuelve next_cursor nulo."
    ),
)
def listar_intervenciones(
    solicitud: Request,
    desde: Annotated[Instant, Query(alias="from", description="Inicio inclusivo en UTC con Z.")],
    hasta: Annotated[Instant, Query(alias="to", description="Fin exclusivo en UTC con Z, posterior a from.")],
    state: Annotated[InterventionState | None, Query(description="Estado persistido.")] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT), BeforeValidator(_validar_entero)] = DEFAULT_LIMIT,
    cursor: Annotated[str | None, Query(description="Cursor opaco de la página anterior del usuario.")] = None,
    usuario: uuid.UUID = Depends(current_user_id),
    consultas: ConsultarIntervenciones = Depends(obtener_consultas),
) -> InterventionListOut:
    _validar_query(solicitud, {"from", "to", "state", "limit", "cursor"})
    intervenciones, siguiente = consultas.listar(usuario, desde, hasta, state, cursor, limit)
    return InterventionListOut(
        data=[InterventionOut.from_intervention(intervencion) for intervencion in intervenciones],
        pagination=PaginationOut.after(siguiente),
    )


@router.get(
    "/{id}",
    response_model=InterventionResponse,
    responses={
        **ERRORES,
        404: {"model": ErrorResponse, "description": "RESOURCE_NOT_FOUND para intervenciones ajenas o inexistentes"},
    },
    description="Devuelve el estado, reglas y decisiones persistidos de una intervención propia.",
)
def obtener_intervencion(
    solicitud: Request,
    id: Annotated[UUIDContrato, Path()],
    usuario: uuid.UUID = Depends(current_user_id),
    consultas: ConsultarIntervenciones = Depends(obtener_consultas),
) -> InterventionResponse:
    _validar_query(solicitud, set())
    return InterventionResponse(data=InterventionOut.from_intervention(consultas.detalle(usuario, id)))


@router.post(
    "/{id}/events",
    response_model=InterventionEventResponse,
    responses={
        **ERRORES,
        404: {"model": ErrorResponse, "description": "RESOURCE_NOT_FOUND"},
        409: {"model": ErrorResponse, "description": "POSTPONE_LIMIT_REACHED, INVALID_STATE o IDEMPOTENCY_CONFLICT"},
    },
    description="Registra la acción sobre el ID definitivo. Un reintento devuelve DUPLICATE y el estado actual.",
)
def registrar_evento(
    solicitud: Request,
    id: Annotated[UUIDContrato, Path()],
    datos: Annotated[InterventionEventIn, Body()],
    usuario: uuid.UUID = Depends(current_user_id),
    registro: RegistrarEvento = Depends(obtener_registro),
) -> InterventionEventResponse:
    _validar_query(solicitud, set())
    acuse, actual = registro.registrar(InterventionEvent(user_id=usuario, intervention_id=id, **datos))
    return InterventionEventResponse(data=InterventionEventOut(
        ack=AckOut.from_acknowledgement(acuse), intervention=InterventionOut.from_intervention(actual),
    ))
