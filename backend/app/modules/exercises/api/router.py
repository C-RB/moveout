import uuid

from fastapi import APIRouter, Depends, Header, Query, Response

from app.modules.exercises.api.dependencies import get_catalog_service, get_preference_service
from app.modules.exercises.api.schemas import (
    ExerciseDetailOut,
    ExerciseDetailResponse,
    ExerciseListOut,
    ExerciseOut,
    PaginationOut,
    PreferenceIn,
    PreferenceOut,
    PreferenceResponse,
)
from app.modules.exercises.application.catalog_service import CatalogService
from app.modules.exercises.application.preference_service import PreferenceService
from app.modules.exercises.domain.repositories import CatalogFilter
from app.shared.auth import current_user_id
from app.shared.errors import ApiError
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT

router = APIRouter()


def parse_if_match(if_match: str | None = Header(None)) -> int:
    version = (if_match or "").strip().strip('"')
    if not version.isdigit():
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "If-Match", "issue": "required"}])
    return int(version)


@router.get("/exercises", response_model=ExerciseListOut)
def list_exercises(
    difficulty: int | None = Query(None, ge=1, le=5),
    context_id: uuid.UUID | None = None,
    requires_camera: bool | None = None,
    excluded: bool = False,
    cursor: str | None = None,
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    user_id: uuid.UUID = Depends(current_user_id),
    catalog: CatalogService = Depends(get_catalog_service),
):
    criteria = CatalogFilter(user_id, excluded, difficulty, requires_camera)
    page = catalog.list_exercises(criteria, context_id, cursor, limit)
    return ExerciseListOut(
        data=[ExerciseOut.from_item(item) for item in page.items],
        pagination=PaginationOut(next_cursor=page.next_cursor, has_more=page.next_cursor is not None),
    )


@router.get("/exercises/{exercise_id}", response_model=ExerciseDetailResponse)
def get_exercise(
    exercise_id: uuid.UUID,
    user_id: uuid.UUID = Depends(current_user_id),
    catalog: CatalogService = Depends(get_catalog_service),
):
    detail = catalog.get_detail(user_id, exercise_id)
    return ExerciseDetailResponse(data=ExerciseDetailOut.from_detail(detail))


@router.get("/me/exercise-preferences/{exercise_id}", response_model=PreferenceResponse)
def get_preference(
    exercise_id: uuid.UUID,
    response: Response,
    user_id: uuid.UUID = Depends(current_user_id),
    service: PreferenceService = Depends(get_preference_service),
):
    exercise, preference = service.get(user_id, exercise_id)
    response.headers["ETag"] = f'"{preference.version}"'
    return PreferenceResponse(data=PreferenceOut.from_preference(exercise, preference))


@router.put("/me/exercise-preferences/{exercise_id}", response_model=PreferenceResponse)
def put_preference(
    exercise_id: uuid.UUID,
    body: PreferenceIn,
    response: Response,
    expected_version: int = Depends(parse_if_match),
    user_id: uuid.UUID = Depends(current_user_id),
    service: PreferenceService = Depends(get_preference_service),
):
    exercise, preference = service.save(user_id, exercise_id, body.to_values(), expected_version)
    response.headers["ETag"] = f'"{preference.version}"'
    return PreferenceResponse(data=PreferenceOut.from_preference(exercise, preference))
