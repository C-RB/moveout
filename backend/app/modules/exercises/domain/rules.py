"""Reglas de personalización de ejercicios (RF-20, RF-21)."""
import uuid
from dataclasses import replace

from app.modules.exercises.domain.entities import (
    Configuration,
    Exercise,
    Preference,
    PreferenceValues,
)

# Límites propuestos: los contratos muestran el esquema pero no fijan los valores.
MIN_SETS, MAX_SETS = 1, 10
MIN_ACTIVE_SECONDS, MAX_ACTIVE_SECONDS = 5, 300
MAX_REST_SECONDS = 300


def default_preference(exercise: Exercise) -> Preference:
    """Valores del catálogo; `version` 0 indica que el usuario aún no guarda nada."""
    values = PreferenceValues(
        sets=exercise.configuration.sets,
        active_seconds=exercise.configuration.active_seconds,
        rest_seconds=exercise.configuration.rest_seconds,
        allowed_context_ids=[],
        excluded=False,
    )
    return Preference(exercise.id, values, version=0, updated_at=None)


def effective_configuration(exercise: Exercise, preference: Preference) -> Configuration:
    return replace(
        exercise.configuration,
        sets=preference.values.sets,
        active_seconds=preference.values.active_seconds,
        rest_seconds=preference.values.rest_seconds,
    )


def find_preference_problems(
    exercise: Exercise, values: PreferenceValues, compatible_context_ids: set[uuid.UUID]
) -> list[dict]:
    problems = []

    def reject(field: str, issue: str) -> None:
        problems.append({"field": field, "issue": issue})

    if not MIN_SETS <= values.sets <= MAX_SETS:
        reject("sets", "out_of_range")
    if not 0 <= values.rest_seconds <= MAX_REST_SECONDS:
        reject("rest_seconds", "out_of_range")
    if not exercise.is_timed and values.active_seconds is not None:
        reject("active_seconds", "not_allowed_for_repetitions")
    if exercise.is_timed and values.active_seconds is None:
        reject("active_seconds", "required_for_timed_exercise")
    elif exercise.is_timed and not MIN_ACTIVE_SECONDS <= values.active_seconds <= MAX_ACTIVE_SECONDS:
        reject("active_seconds", "out_of_range")
    if not set(values.allowed_context_ids) <= compatible_context_ids:
        reject("allowed_context_ids", "not_owned_or_incompatible")
    return problems
