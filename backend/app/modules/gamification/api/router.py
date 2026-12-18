import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Request

from app.modules.gamification.api.dependencies import (
    get_challenge_service,
    get_progress_service,
    get_trophy_service,
)
from app.modules.gamification.api.schemas import (
    ChallengeListOut,
    ChallengeOut,
    GamificationProgressOut,
    GamificationProgressResponse,
    TrophyListOut,
    TrophyOut,
)
from app.modules.gamification.application.challenge_service import ChallengeService
from app.modules.gamification.application.progress_service import ProgressService
from app.modules.gamification.application.trophy_service import TrophyService
from app.shared.auth import current_user_id
from app.shared.errors import ApiError
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.shared.schemas import ErrorResponse, PaginationOut

router = APIRouter()

_ERRORES_DESAFIOS = {
    400: {"model": ErrorResponse, "description": "INVALID_CURSOR"},
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED"},
    422: {"model": ErrorResponse, "description": "VALIDATION_ERROR"},
    500: {"model": ErrorResponse, "description": "INTERNAL_ERROR"},
}

_ERRORES_PROGRESO = {
    401: {"model": ErrorResponse, "description": "UNAUTHENTICATED"},
    422: {"model": ErrorResponse, "description": "VALIDATION_ERROR"},
    500: {"model": ErrorResponse, "description": "INTERNAL_ERROR"},
}


def _validar_query(solicitud: Request) -> None:
    permitidos = {"week_start", "limit", "cursor"}
    problemas = [
        {
            "field": f"query.{nombre}",
            "issue": "extra_forbidden" if nombre not in permitidos else "duplicate",
        }
        for nombre in sorted(solicitud.query_params)
        if nombre not in permitidos or len(solicitud.query_params.getlist(nombre)) != 1
    ]
    if problemas:
        raise ApiError(422, "VALIDATION_ERROR", problemas)


def _validar_entrada_progreso(solicitud: Request, cuerpo: bytes) -> None:
    problemas = []
    for nombre in sorted(solicitud.query_params):
        problemas.append({
            "field": f"query.{nombre}",
            "issue": (
                "duplicate"
                if len(solicitud.query_params.getlist(nombre)) != 1
                else "extra_forbidden"
            ),
        })
    if cuerpo:
        problemas.append({"field": "body", "issue": "extra_forbidden"})
    if problemas:
        raise ApiError(422, "VALIDATION_ERROR", problemas)


@router.get("/gamification/trophies", response_model=TrophyListOut)
def list_trophies(
    unlocked: bool | None = None,
    cursor: str | None = None,
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    user_id: uuid.UUID = Depends(current_user_id),
    service: TrophyService = Depends(get_trophy_service),
):
    page = service.list_trophies(user_id, unlocked, cursor, limit)
    return TrophyListOut(
        data=[TrophyOut.from_trophy(trophy) for trophy in page.trophies],
        pagination=PaginationOut.after(page.next_cursor),
    )


@router.get(
    "/gamification/challenges",
    response_model=ChallengeListOut,
    responses=_ERRORES_DESAFIOS,
    description=(
        "Lista los desafíos semanales propios desde la semana lógica vigente hacia atrás. "
        "El filtro week_start consulta exclusivamente ese lunes lógico; el cursor es opaco y "
        "continúa por semanas anteriores del mismo propietario."
    ),
)
def list_challenges(
    solicitud: Request,
    week_start: date | None = None,
    cursor: str | None = None,
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    user_id: uuid.UUID = Depends(current_user_id),
    service: ChallengeService = Depends(get_challenge_service),
):
    _validar_query(solicitud)
    if week_start is not None and week_start.weekday() != 0:
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "week_start", "issue": "not_monday"}])
    page = service.listar(user_id, week_start, cursor, limit)
    return ChallengeListOut(
        data=[ChallengeOut.from_challenge(challenge) for challenge in page.challenges],
        pagination=PaginationOut.after(page.next_cursor),
    )


@router.get(
    "/gamification/progress",
    response_model=GamificationProgressResponse,
    responses=_ERRORES_PROGRESO,
    description=(
        "Devuelve las rachas y el perdón acreditados desde el alta, el desafío semanal "
        "vigente y el total de trofeos desbloqueados propios, sin XP. GET sin parámetros "
        "ni cuerpo."
    ),
)
async def get_progress(
    solicitud: Request,
    user_id: uuid.UUID = Depends(current_user_id),
    service: ProgressService = Depends(get_progress_service),
):
    _validar_entrada_progreso(solicitud, await solicitud.body())
    return GamificationProgressResponse(
        data=GamificationProgressOut.from_progress(service.obtener(user_id))
    )
