"""Forma JSON de las peticiones y respuestas, según los contratos."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt

from app.modules.exercises.application.catalog_service import CatalogItem, ExerciseDetail
from app.modules.exercises.domain import rules
from app.modules.exercises.domain.entities import Exercise, Preference, PreferenceValues


class SafetyOut(BaseModel):
    space_required: str
    precautions: list[str]
    stop_if: list[str]
    alternative_exercise_id: uuid.UUID | None
    reference: str
    reviewed: bool


class ExerciseOut(BaseModel):
    id: uuid.UUID
    name: str
    category: str
    pause_types: list[str]
    difficulty: int
    compatible_context_ids: list[uuid.UUID]
    requires_camera: bool
    sets: int
    repetitions: int | None
    active_seconds: int | None
    seconds_per_rep_estimate: int | None
    rest_seconds: int
    steps: list[str]
    safety: SafetyOut
    estimated_duration_seconds: int

    @classmethod
    def from_item(cls, item: CatalogItem) -> "ExerciseOut":
        exercise = item.exercise
        configuration = exercise.configuration
        return cls(
            id=exercise.id,
            name=exercise.name,
            category=exercise.category,
            pause_types=exercise.pause_types,
            difficulty=exercise.difficulty,
            compatible_context_ids=item.compatible_context_ids,
            requires_camera=exercise.requires_camera,
            sets=configuration.sets,
            repetitions=configuration.repetitions,
            active_seconds=configuration.active_seconds,
            seconds_per_rep_estimate=configuration.seconds_per_rep,
            rest_seconds=configuration.rest_seconds,
            steps=exercise.steps,
            safety=SafetyOut(
                space_required=exercise.space_required,
                precautions=exercise.precautions,
                stop_if=exercise.stop_signals,
                alternative_exercise_id=exercise.alternative_exercise_id,
                reference=exercise.reference,
                reviewed=exercise.reviewed,
            ),
            estimated_duration_seconds=configuration.estimated_duration_seconds,
        )


class PaginationOut(BaseModel):
    next_cursor: str | None
    has_more: bool


class ExerciseListOut(BaseModel):
    data: list[ExerciseOut]
    pagination: PaginationOut


class PreferenceOut(BaseModel):
    exercise_id: uuid.UUID
    sets: int
    active_seconds: int | None
    rest_seconds: int
    allowed_context_ids: list[uuid.UUID]
    excluded: bool
    estimated_duration_seconds: int
    version: int
    updated_at: datetime | None

    @classmethod
    def from_preference(cls, exercise: Exercise, preference: Preference) -> "PreferenceOut":
        values = preference.values
        return cls(
            exercise_id=preference.exercise_id,
            sets=values.sets,
            active_seconds=values.active_seconds,
            rest_seconds=values.rest_seconds,
            allowed_context_ids=values.allowed_context_ids,
            excluded=values.excluded,
            estimated_duration_seconds=rules.effective_configuration(
                exercise, preference
            ).estimated_duration_seconds,
            version=preference.version,
            updated_at=preference.updated_at,
        )


class PreferenceResponse(BaseModel):
    data: PreferenceOut


class PreferenceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # El contrato no admite "2" por entero ni 0 por booleano.
    sets: StrictInt
    active_seconds: StrictInt | None
    rest_seconds: StrictInt
    allowed_context_ids: list[uuid.UUID]
    excluded: StrictBool

    def to_values(self) -> PreferenceValues:
        return PreferenceValues(**self.model_dump())


class EffectiveConfigurationOut(BaseModel):
    sets: int
    repetitions: int | None
    active_seconds: int | None
    rest_seconds: int
    estimated_duration_seconds: int


class ConstraintsOut(BaseModel):
    min_sets: int
    max_sets: int
    min_active_seconds: int | None
    max_active_seconds: int | None
    max_rest_seconds: int

    @classmethod
    def for_exercise(cls, exercise: Exercise) -> "ConstraintsOut":
        return cls(
            min_sets=rules.MIN_SETS,
            max_sets=rules.MAX_SETS,
            min_active_seconds=rules.MIN_ACTIVE_SECONDS if exercise.is_timed else None,
            max_active_seconds=rules.MAX_ACTIVE_SECONDS if exercise.is_timed else None,
            max_rest_seconds=rules.MAX_REST_SECONDS,
        )


class ExerciseDetailOut(BaseModel):
    exercise: ExerciseOut
    preference: PreferenceOut | None
    effective_configuration: EffectiveConfigurationOut
    constraints: ConstraintsOut

    @classmethod
    def from_detail(cls, detail: ExerciseDetail) -> "ExerciseDetailOut":
        exercise = detail.item.exercise
        configuration = detail.effective_configuration
        saved = detail.saved_preference
        return cls(
            exercise=ExerciseOut.from_item(detail.item),
            preference=PreferenceOut.from_preference(exercise, saved) if saved else None,
            effective_configuration=EffectiveConfigurationOut(
                sets=configuration.sets,
                repetitions=configuration.repetitions,
                active_seconds=configuration.active_seconds,
                rest_seconds=configuration.rest_seconds,
                estimated_duration_seconds=configuration.estimated_duration_seconds,
            ),
            constraints=ConstraintsOut.for_exercise(exercise),
        )


class ExerciseDetailResponse(BaseModel):
    data: ExerciseDetailOut
