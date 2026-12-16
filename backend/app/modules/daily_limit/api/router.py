import uuid

from fastapi import APIRouter, Depends, Response

from app.modules.daily_limit.api.dependencies import get_daily_limit_service
from app.modules.daily_limit.api.schemas import DailyLimitOut, DailyLimitResponse
from app.modules.daily_limit.application.daily_limit_service import DailyLimitService
from app.shared.auth import current_user_id

router = APIRouter()


@router.get("/me/daily-limit", response_model=DailyLimitResponse)
def get_daily_limit(
    response: Response,
    user_id: uuid.UUID = Depends(current_user_id),
    service: DailyLimitService = Depends(get_daily_limit_service),
):
    limit = service.get(user_id)
    response.headers["ETag"] = f'"{limit.version}"'
    return DailyLimitResponse(data=DailyLimitOut.from_limit(limit))
