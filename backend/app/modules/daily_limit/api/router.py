import uuid

from fastapi import APIRouter, Depends, Header, Response

from app.modules.daily_limit.api.dependencies import get_daily_limit_service
from app.modules.daily_limit.api.schemas import DailyLimitInput, DailyLimitOut, DailyLimitResponse
from app.modules.daily_limit.application.daily_limit_service import DailyLimitService
from app.shared.auth import current_user_id
from app.shared.errors import ApiError

router = APIRouter()


def parse_if_match(if_match: str | None = Header(None)) -> int:
    version = (if_match or "").strip().strip('"')
    if not version.isdigit():
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "If-Match", "issue": "required"}])
    return int(version)


@router.get("/me/daily-limit", response_model=DailyLimitResponse)
def get_daily_limit(
    response: Response,
    user_id: uuid.UUID = Depends(current_user_id),
    service: DailyLimitService = Depends(get_daily_limit_service),
):
    limit = service.get(user_id)
    response.headers["ETag"] = f'"{limit.version}"'
    return DailyLimitResponse(data=DailyLimitOut.from_limit(limit))


@router.put("/me/daily-limit", response_model=DailyLimitResponse)
def put_daily_limit(
    body: DailyLimitInput,
    response: Response,
    expected_version: int = Depends(parse_if_match),
    user_id: uuid.UUID = Depends(current_user_id),
    service: DailyLimitService = Depends(get_daily_limit_service),
):
    limit = service.update(user_id, body.to_values(), expected_version)
    response.headers["ETag"] = f'"{limit.version}"'
    return DailyLimitResponse(data=DailyLimitOut.from_limit(limit))
