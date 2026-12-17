import uuid
from collections.abc import Callable

from app.modules.exercises.application.catalog_service import CatalogService
from app.modules.exercises.domain.entities import Exercise, Preference, PreferenceValues
from app.modules.exercises.domain.repositories import ContextRepository, PreferenceRepository
from app.modules.exercises.domain.rules import default_preference, find_preference_problems
from app.shared.errors import ApiError


class PreferenceService:
    def __init__(
        self,
        catalog: CatalogService,
        contexts: ContextRepository,
        preferences: PreferenceRepository,
        commit: Callable[[], None],
    ):
        self._catalog = catalog
        self._contexts = contexts
        self._preferences = preferences
        self._commit = commit

    def get(self, user_id: uuid.UUID, exercise_id: uuid.UUID) -> tuple[Exercise, Preference]:
        exercise = self._catalog.require_published(exercise_id)
        saved = self._preferences.get(user_id, exercise_id)
        return exercise, saved or default_preference(exercise)

    def list_saved(self, user_id: uuid.UUID) -> list[tuple[Exercise, Preference]]:
        """Las preferencias guardadas (versión >= 1) de ejercicios que siguen publicados.

        Lo usa la instantánea de sincronización (#28); sin guardar rige la configuración del ejercicio.
        """
        saved = []
        for preference in self._preferences.find(user_id):
            exercise = self._catalog.get_published(preference.exercise_id)
            if exercise is not None:
                saved.append((exercise, preference))
        return saved

    def save(
        self,
        user_id: uuid.UUID,
        exercise_id: uuid.UUID,
        values: PreferenceValues,
        expected_version: int,
    ) -> tuple[Exercise, Preference]:
        exercise = self._catalog.require_published(exercise_id)
        self._validate(user_id, exercise, values)

        # La primera escritura usa If-Match "0".
        if expected_version == 0:
            saved = self._preferences.create(user_id, exercise_id, values)
        else:
            saved = self._preferences.replace(user_id, exercise_id, values, expected_version)
        if not saved:
            raise ApiError(412, "VERSION_CONFLICT")

        self._preferences.incrementar_configuracion(user_id)
        self._commit()
        return exercise, self._preferences.get(user_id, exercise_id)

    def _validate(self, user_id: uuid.UUID, exercise: Exercise, values: PreferenceValues) -> None:
        compatible = set(self._contexts.ids_by_category(user_id).get(exercise.category, []))
        problems = find_preference_problems(exercise, values, compatible)
        if problems:
            raise ApiError(422, "VALIDATION_ERROR", problems)
