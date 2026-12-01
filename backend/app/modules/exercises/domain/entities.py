import uuid
from dataclasses import dataclass
from datetime import datetime


def estimate_duration_seconds(sets: int, work_seconds_per_set: int, rest_seconds: int) -> int:
    """El descanso va solo entre series (el contrato no fija la fórmula)."""
    return sets * work_seconds_per_set + (sets - 1) * rest_seconds


@dataclass(frozen=True)
class Configuration:

    sets: int
    repetitions: int | None
    active_seconds: int | None
    rest_seconds: int
    seconds_per_rep: int | None

    @property
    def estimated_duration_seconds(self) -> int:
        work = self.active_seconds or (self.repetitions or 0) * (self.seconds_per_rep or 0)
        return estimate_duration_seconds(self.sets, work, self.rest_seconds)


@dataclass(frozen=True)
class Exercise:
    id: uuid.UUID
    name: str
    category: str
    pause_types: list[str]
    difficulty: int
    requires_camera: bool
    configuration: Configuration
    steps: list[str]
    space_required: str
    precautions: list[str]
    stop_signals: list[str]
    alternative_exercise_id: uuid.UUID | None
    reference: str
    reviewed: bool

    @property
    def is_timed(self) -> bool:
        return self.configuration.active_seconds is not None


@dataclass(frozen=True)
class PreferenceValues:

    sets: int
    active_seconds: int | None
    rest_seconds: int
    allowed_context_ids: list[uuid.UUID]
    excluded: bool


@dataclass(frozen=True)
class Preference:
    exercise_id: uuid.UUID
    values: PreferenceValues
    version: int
    updated_at: datetime | None
