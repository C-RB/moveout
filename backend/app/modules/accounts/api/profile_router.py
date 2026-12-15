import re
import uuid

from fastapi import APIRouter, Depends, Header, Response

from app.modules.accounts.api.dependencies import get_profile_service
from app.modules.accounts.api.schemas import (
    GamificationSummaryOut,
    PendingTimeZoneOut,
    ProfileOut,
    ProfilePatch,
    ProfileResponse,
    ProfileSettingsOut,
    ProfileSettingsPatch,
    ProfileSettingsResponse,
)
from app.modules.accounts.application.profile_service import ProfileService
from app.shared.auth import current_user_id
from app.shared.errors import ApiError
from app.shared.schemas import ErrorResponse

router = APIRouter(tags=["Perfil y preferencias"])


def _version_etag(version: int) -> str:
    return f'"{version}"'


def _parse_if_match(if_match: str | None) -> int:
    if if_match is None or re.fullmatch(r'"[1-9][0-9]*"', if_match.strip()) is None:
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "If-Match", "issue": "quoted_version_required"}])
    return int(if_match.strip()[1:-1])


def _settings_response(config, pending) -> ProfileSettingsResponse:
    return ProfileSettingsResponse(
        data=ProfileSettingsOut(
            intervention_level=config.intervention_level,
            time_zone=config.time_zone,
            version=config.version,
            updated_at=config.updated_at,
            pending=(
                PendingTimeZoneOut(time_zone=pending.time_zone, effective_from=pending.effective_from)
                if pending is not None else None
            ),
        )
    )


@router.get("/me", response_model=ProfileResponse, responses={404: {"model": ErrorResponse}})
def obtener_perfil(
    response: Response,
    user_id: uuid.UUID = Depends(current_user_id),
    service: ProfileService = Depends(get_profile_service),
):
    view = service.get_profile(user_id)
    response.headers["ETag"] = _version_etag(view.account.version)
    response.headers["Cache-Control"] = "no-store"
    return ProfileResponse(data=ProfileOut(
        id=view.account.id,
        email=view.account.email,
        name=view.account.name,
        created_at=view.account.created_at,
        version=view.account.version,
        updated_at=view.account.updated_at,
        intervention_level=view.intervention_level,
        gamification=GamificationSummaryOut(**view.gamification),
    ))


@router.patch(
    "/me", response_model=ProfileResponse,
    responses={412: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def actualizar_perfil(
    body: ProfilePatch,
    response: Response,
    if_match: str | None = Header(None, alias="If-Match"),
    user_id: uuid.UUID = Depends(current_user_id),
    service: ProfileService = Depends(get_profile_service),
):
    account = service.update_profile(user_id, body.name, _parse_if_match(if_match))
    view = service.get_profile(user_id)
    response.headers["ETag"] = _version_etag(account.version)
    response.headers["Cache-Control"] = "no-store"
    return ProfileResponse(data=ProfileOut(
        id=account.id,
        email=account.email,
        name=account.name,
        created_at=account.created_at,
        version=account.version,
        updated_at=account.updated_at,
        intervention_level=view.intervention_level,
        gamification=GamificationSummaryOut(**view.gamification),
    ))


@router.get("/me/settings", response_model=ProfileSettingsResponse)
def obtener_preferencias(
    response: Response,
    user_id: uuid.UUID = Depends(current_user_id),
    service: ProfileService = Depends(get_profile_service),
):
    config, pending = service.get_settings(user_id)
    response.headers["ETag"] = _version_etag(config.version)
    response.headers["Cache-Control"] = "no-store"
    return _settings_response(config, pending)


@router.patch(
    "/me/settings", response_model=ProfileSettingsResponse,
    responses={412: {"model": ErrorResponse}, 422: {"model": ErrorResponse}},
)
def actualizar_preferencias(
    body: ProfileSettingsPatch,
    response: Response,
    if_match: str | None = Header(None, alias="If-Match"),
    user_id: uuid.UUID = Depends(current_user_id),
    service: ProfileService = Depends(get_profile_service),
):
    config, pending = service.update_settings(
        user_id,
        intervention_level=body.intervention_level,
        time_zone=body.time_zone,
        expected_version=_parse_if_match(if_match),
    )
    response.headers["ETag"] = _version_etag(config.version)
    response.headers["Cache-Control"] = "no-store"
    return _settings_response(config, pending)
