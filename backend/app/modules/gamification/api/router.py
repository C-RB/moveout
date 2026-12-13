import uuid

from fastapi import APIRouter, Depends, Query

from app.modules.gamification.api.dependencies import get_trophy_service
from app.modules.gamification.api.schemas import TrophyListOut, TrophyOut
from app.modules.gamification.application.trophy_service import TrophyService
from app.shared.auth import current_user_id
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.shared.schemas import PaginationOut

router = APIRouter()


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
