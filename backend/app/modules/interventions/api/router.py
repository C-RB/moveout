import re
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BeforeValidator

from app.modules.interventions.api.dependencies import obtener_consultas
from app.modules.interventions.api.schemas import ErrorResponse, InterventionListOut, InterventionOut, InterventionResponse
from app.modules.interventions.application.consultar import ConsultarIntervenciones
from app.modules.interventions.domain.entities import InterventionState
from app.shared.auth import current_user_id
from app.shared.errors import ApiError
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.shared.schemas import Instant, PaginationOut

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


def _validar_uuid(valor: str) -> str:
    if not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", valor):
        raise ValueError("El UUID debe tener formato 8-4-4-4-12")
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
    id: Annotated[uuid.UUID, Path(), BeforeValidator(_validar_uuid)],
    usuario: uuid.UUID = Depends(current_user_id),
    consultas: ConsultarIntervenciones = Depends(obtener_consultas),
) -> InterventionResponse:
    _validar_query(solicitud, set())
    return InterventionResponse(data=InterventionOut.from_intervention(consultas.detalle(usuario, id)))
