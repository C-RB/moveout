import re
import uuid

from fastapi import APIRouter, Depends, Header, Query, Response

from app.modules.daily_limit.api.dependencies import (
    get_daily_limit_service,
    get_rules_state_service,
    get_suggestion_service,
)
from app.modules.daily_limit.api.schemas import (
    MAX_PACKAGE_LENGTH,
    DailyLimitInput,
    DailyLimitOut,
    DailyLimitResponse,
    RulesStateOut,
    RulesStateResponse,
    SuggestionOut,
    SuggestionResponse,
)
from app.modules.daily_limit.application.daily_limit_service import DailyLimitService
from app.modules.daily_limit.application.rules_state_service import RulesStateService
from app.modules.daily_limit.application.suggestion_service import SuggestionService
from app.shared.auth import current_user_id
from app.shared.errors import ApiError

router = APIRouter()

PACKAGE_NAME = re.compile(r"[A-Za-z0-9_.]+")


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


def parse_app_packages(app_package: list[str] = Query([])) -> list[str]:
    """?app_package= repetible: lista no vacía de paquetes válidos. Los repetidos cuentan una vez."""
    if not app_package or not all(
        PACKAGE_NAME.fullmatch(package) and len(package) <= MAX_PACKAGE_LENGTH for package in app_package
    ):
        raise ApiError(400, "INVALID_QUERY", [{"field": "app_package", "issue": "invalid"}])
    return sorted(set(app_package))


@router.get("/me/daily-limit/suggestion", response_model=SuggestionResponse, response_model_by_alias=True)
def get_suggestion(
    app_packages: list[str] = Depends(parse_app_packages),
    user_id: uuid.UUID = Depends(current_user_id),
    service: SuggestionService = Depends(get_suggestion_service),
):
    return SuggestionResponse(data=SuggestionOut.from_suggestion(service.suggest(user_id, app_packages)))


@router.get("/me/rules-state", response_model=RulesStateResponse)
def get_rules_state(
    user_id: uuid.UUID = Depends(current_user_id),
    service: RulesStateService = Depends(get_rules_state_service),
):
    return RulesStateResponse(data=RulesStateOut.from_state(service.get(user_id)))
