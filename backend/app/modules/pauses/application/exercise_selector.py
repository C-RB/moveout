import uuid
from collections.abc import Callable
from dataclasses import dataclass

from app.modules.exercises.domain.entities import Configuration, Exercise
from app.modules.exercises.domain.repositories import (
    CatalogFilter,
    ContextRepository,
    ExerciseRepository,
    PreferenceRepository,
)
from app.modules.exercises.domain.rules import default_preference, effective_configuration
from app.modules.pauses.domain.entities import PauseRequest
from app.modules.pauses.domain.escalado import escalar_duracion
from app.shared.errors import ApiError

MAX_CANDIDATES = 1000


@dataclass(frozen=True)
class Selection:
    exercise: Exercise
    pause_type: str
    configuration: Configuration


class ExerciseSelector:
    def __init__(
        self,
        exercises: ExerciseRepository,
        contexts: ContextRepository,
        preferences: PreferenceRepository,
        choose: Callable[[list[Exercise]], Exercise],
    ):
        self._exercises = exercises
        self._contexts = contexts
        self._preferences = preferences
        self._choose = choose

    def select(self, request: PauseRequest, multiplier: int = 1) -> Selection:
        """Ejercicio de la pausa, el tipo con que queda registrada y su configuración efectiva."""
        categories = self._categories_of_context(request)
        if request.exercise_id is not None:
            exercise = self._require_chosen(request, categories)
            return Selection(exercise, exercise.pause_types[0], self._configuration(request, exercise, 1))
        exercise = self._choose(self._candidates(request, categories, multiplier))
        return Selection(exercise, request.pause_type, self._configuration(request, exercise, multiplier))

    def _configuration(self, request: PauseRequest, exercise: Exercise, multiplier: int) -> Configuration | None:
        preference = self._preferences.get(request.user_id, exercise.id) or default_preference(exercise)
        return escalar_duracion(effective_configuration(exercise, preference), multiplier)

    def _categories_of_context(self, request: PauseRequest) -> set[str] | None:
        if request.context_id is None:
            return None
        categories = self._contexts.categories_of(request.user_id, request.context_id)
        if categories is None:
            raise ApiError(422, "VALIDATION_ERROR", [{"field": "context_id", "issue": "unknown"}])
        return categories

    def _require_chosen(self, request: PauseRequest, categories: set[str] | None) -> Exercise:
        exercise = self._exercises.get_published(request.exercise_id)
        if exercise is None:
            raise ApiError(422, "VALIDATION_ERROR", [{"field": "exercise_id", "issue": "unknown"}])
        fits_context = categories is None or exercise.category in categories
        if not (fits_context and exercise.pause_types and self._can_verify(exercise, request)):
            raise ApiError(409, "NO_COMPATIBLE_EXERCISE")
        return exercise

    def _candidates(self, request: PauseRequest, categories: set[str] | None, multiplier: int) -> list[Exercise]:
        criteria = CatalogFilter(request.user_id, categories=categories, pause_type=request.pause_type)
        found = [
            exercise
            for exercise in self._exercises.find_published(criteria, None, MAX_CANDIDATES)
            if self._can_verify(exercise, request)
            and self._is_allowed(exercise.id, request)
            and self._configuration(request, exercise, multiplier) is not None
        ]
        if not found:
            raise ApiError(409, "NO_COMPATIBLE_EXERCISE")
        return found

    def _can_verify(self, exercise: Exercise, request: PauseRequest) -> bool:
        # Un ejercicio con cámara también se puede hacer en modo manual.
        return request.verification_method == "MANUAL" or exercise.requires_camera

    def _is_allowed(self, exercise_id: uuid.UUID, request: PauseRequest) -> bool:
        preference = self._preferences.get(request.user_id, exercise_id)
        if request.context_id is None or preference is None:
            return True
        allowed = preference.values.allowed_context_ids
        return not allowed or request.context_id in allowed
