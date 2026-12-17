import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.modules.pauses.api.dependencies import get_pause_service, obtener_servicio_resultados
from app.modules.pauses.api.schemas import (
    PauseIn,
    PauseListOut,
    PauseOut,
    PauseResponse,
    PauseState,
    ResultadoPausaIn,
    ResultadoPausaOut,
    ResultadoPausaResponse,
)
from app.modules.pauses.application.pause_service import PauseService
from app.modules.pauses.application.servicio_resultados import ServicioResultados
from app.shared.auth import current_user_id
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.shared.schemas import Instant, PaginationOut

router = APIRouter()


@router.post("/pauses", response_model=PauseResponse, status_code=201)
def start_pause(
    body: PauseIn,
    response: Response,
    user_id: uuid.UUID = Depends(current_user_id),
    service: PauseService = Depends(get_pause_service),
):
    pause, created = service.start(body.to_request(user_id))
    if not created:
        response.status_code = 200
    return PauseResponse(data=PauseOut.from_pause(pause))


@router.get("/pauses", response_model=PauseListOut)
def list_pauses(
    started_from: Annotated[Instant, Query(alias="from")],
    started_before: Annotated[Instant, Query(alias="to")],
    state: PauseState | None = None,
    cursor: str | None = None,
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    user_id: uuid.UUID = Depends(current_user_id),
    service: PauseService = Depends(get_pause_service),
):
    page = service.list_pauses(user_id, started_from, started_before, state, cursor, limit)
    return PauseListOut(
        data=[PauseOut.from_pause(pause) for pause in page.pauses],
        pagination=PaginationOut.after(page.next_cursor),
    )


@router.get("/pauses/{pause_id}", response_model=PauseResponse)
def get_pause(
    pause_id: uuid.UUID,
    user_id: uuid.UUID = Depends(current_user_id),
    service: PauseService = Depends(get_pause_service),
):
    return PauseResponse(data=PauseOut.from_pause(service.get(user_id, pause_id)))


@router.post("/pauses/{pause_id}/results", response_model=ResultadoPausaResponse)
def registrar_resultado_pausa(
    pause_id: uuid.UUID,
    body: ResultadoPausaIn,
    usuario_id: uuid.UUID = Depends(current_user_id),
    servicio: ServicioResultados = Depends(obtener_servicio_resultados),
):
    respuesta = servicio.registrar(usuario_id, pause_id, body.a_resultado(pause_id))
    return ResultadoPausaResponse(data=ResultadoPausaOut.desde_respuesta(respuesta))
