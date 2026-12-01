"""Casos de uso del catálogo (#32, #33)."""
import uuid
from dataclasses import dataclass

from app.modules.exercises.domain.entities import Configuration, Exercise, Preference
from app.modules.exercises.domain.repositories import (
    CatalogFilter,
    ContextRepository,
    ExerciseRepository,
    PreferenceRepository,
)
from app.modules.exercises.domain.rules import default_preference, effective_configuration
from app.shared.errors import ApiError
from app.shared.pagination import decode_cursor, encode_cursor


@dataclass(frozen=True)
class CatalogItem:
    exercise: Exercise
    compatible_context_ids: list[uuid.UUID]


@dataclass(frozen=True)
class CatalogPage:
    items: list[CatalogItem]
    next_cursor: str | None


@dataclass(frozen=True)
class ExerciseDetail:
    item: CatalogItem
    saved_preference: Preference | None
    effective_configuration: Configuration


class CatalogService:
    def __init__(
        self,
        exercises: ExerciseRepository,
        contexts: ContextRepository,
        preferences: PreferenceRepository,
    ):
        self._exercises = exercises
        self._contexts = contexts
        self._preferences = preferences

    def list_exercises(
        self,
        criteria: CatalogFilter,
        context_id: uuid.UUID | None,
        cursor: str | None,
        limit: int,
    ) -> CatalogPage:
        if context_id is not None:
            criteria = self._restrict_to_context(criteria, context_id)
        after = decode_cursor(cursor) if cursor else None
        # Se pide uno de más para saber si hay otra página.
        found = self._exercises.find_published(criteria, after, limit + 1)
        page = found[:limit]
        has_more = len(found) > limit
        next_cursor = encode_cursor(page[-1].name, page[-1].id) if has_more else None
        return CatalogPage(self._with_contexts(criteria.user_id, page), next_cursor)

    def get_detail(self, user_id: uuid.UUID, exercise_id: uuid.UUID) -> ExerciseDetail:
        exercise = self.require_published(exercise_id)
        saved = self._preferences.get(user_id, exercise_id)
        current = saved or default_preference(exercise)
        item = self._with_contexts(user_id, [exercise])[0]
        return ExerciseDetail(item, saved, effective_configuration(exercise, current))

    def require_published(self, exercise_id: uuid.UUID) -> Exercise:
        exercise = self._exercises.get_published(exercise_id)
        if exercise is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        return exercise

    def _restrict_to_context(self, criteria: CatalogFilter, context_id: uuid.UUID) -> CatalogFilter:
        categories = self._contexts.categories_of(criteria.user_id, context_id)
        if categories is None:
            raise ApiError(422, "VALIDATION_ERROR", [{"field": "context_id", "issue": "unknown"}])
        return CatalogFilter(
            criteria.user_id,
            criteria.only_excluded,
            criteria.difficulty,
            criteria.requires_camera,
            categories,
        )

    def _with_contexts(self, user_id: uuid.UUID, exercises: list[Exercise]) -> list[CatalogItem]:
        ids_by_category = self._contexts.ids_by_category(user_id)
        return [CatalogItem(item, ids_by_category.get(item.category, [])) for item in exercises]
