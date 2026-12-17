import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class PauseRequest:
    user_id: uuid.UUID
    operation_id: uuid.UUID
    local_pause_id: uuid.UUID
    occurred_at: datetime
    intervention_id: uuid.UUID | None
    context_id: uuid.UUID | None
    pause_type: str | None
    exercise_id: uuid.UUID | None
    spin_id: uuid.UUID | None
    verification_method: str
    config_version: int


@dataclass(frozen=True)
class FrozenConfiguration:
    """Se copia al iniciar: editar las preferencias después no la cambia."""

    sets: int
    repetitions: int | None
    active_seconds: int | None
    rest_seconds: int
    estimated_duration_seconds: int


@dataclass(frozen=True)
class Pause:
    id: uuid.UUID
    user_id: uuid.UUID
    local_pause_id: uuid.UUID
    intervention_id: uuid.UUID | None
    origin: str
    context_id: uuid.UUID | None
    exercise_id: uuid.UUID
    spin_id: uuid.UUID | None
    pause_type: str
    verification_method: str
    config_version: int
    state: str
    started_at: datetime
    configuration: FrozenConfiguration

    def was_created_by(self, request: PauseRequest) -> bool:
        same_origin = (
            self.local_pause_id == request.local_pause_id
            and self.started_at == request.occurred_at
            and self.intervention_id == request.intervention_id
            and self.spin_id == request.spin_id
            and self.context_id == request.context_id
            and self.verification_method == request.verification_method
            and self.config_version == request.config_version
        )
        # La petición trae el ejercicio o el tipo de pausa, no ambos.
        same_exercise = request.exercise_id in (None, self.exercise_id)
        same_type = request.pause_type in (None, self.pause_type)
        return same_origin and same_exercise and same_type


@dataclass(frozen=True)
class GiroDePausa:
    """Lo que la pausa necesita saber de un giro de la ruleta."""

    id: uuid.UUID
    intervention_id: uuid.UUID
    outcome: str
    pause_type: str | None
    multiplier: int
    accepted: bool
    discarded: bool
    used: bool

    def sirve_para_pausa(self) -> bool:
        return self.outcome == "ACTIVITY" and self.accepted and not self.discarded and not self.used
