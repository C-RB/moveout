import uuid

from fastapi import APIRouter, Depends, Query

from app.modules.exercises.api.dependencies import get_catalog_service
from app.modules.exercises.api.schemas import (
    ExerciseDetailOut,
    ExerciseDetailResponse,
    ExerciseListOut,
    ExerciseOut,
    PaginationOut,
)
from app.modules.exercises.application.catalog_service import CatalogService
from app.modules.exercises.domain.repositories import CatalogFilter
from app.shared.auth import current_user_id
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT

router = APIRouter()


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
