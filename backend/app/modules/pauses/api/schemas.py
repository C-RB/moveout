import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from app.modules.pauses.domain.entities import Pause, PauseRequest
from app.shared.schemas import Instant, PaginationOut

PauseType = Literal[
    "ESTIRAMIENTO_RAPIDO",
    "RESET_POSTURA",
    "PAUSA_OCULAR",
    "CAMINAR_UNOS_PASOS",
    "BAJO_IMPACTO",
    "EJERCICIOS_CORTOS",
]
PauseState = Literal["STARTED", "COMPLETED", "ABANDONED", "CANCELLED"]
MAX_INTEGER = 2**31 - 1


class PauseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation_id: uuid.UUID
    local_pause_id: uuid.UUID
    occurred_at: Instant
    context_id: uuid.UUID | None
    verification_method: Literal["MANUAL", "MEDIAPIPE"]
    config_version: StrictInt = Field(ge=1, le=MAX_INTEGER)
    # Opcionales, pero el contrato no admite enviarlos como null.
    intervention_id: uuid.UUID = Field(default=None)
    pause_type: PauseType = Field(default=None)
    exercise_id: uuid.UUID = Field(default=None)
    spin_id: uuid.UUID = Field(default=None)

    @model_validator(mode="after")
    def require_one_source(self):
        sources = [self.pause_type, self.exercise_id, self.spin_id]
        if sum(source is not None for source in sources) != 1:
            raise ValueError("send exactly one of pause_type, exercise_id or spin_id")
        # La ruleta aún no existe.
        if self.spin_id is not None:
            raise ValueError("spin_id is not supported yet")
        return self

    def to_request(self, user_id: uuid.UUID) -> PauseRequest:
        return PauseRequest(user_id=user_id, **self.model_dump(exclude={"spin_id"}))


class EffectiveConfigurationOut(BaseModel):
    sets: int
    repetitions: int | None
    active_seconds: int | None
    rest_seconds: int
    estimated_duration_seconds: int


class PauseOut(BaseModel):
    id: uuid.UUID
    local_pause_id: uuid.UUID
    intervention_id: uuid.UUID | None
    origin: str
    exercise_id: uuid.UUID
    pause_type: str
    context_id: uuid.UUID | None
    state: str
    started_at: datetime
    effective_configuration: EffectiveConfigurationOut
    estimated_duration_seconds: int

    @classmethod
    def from_pause(cls, pause: Pause) -> "PauseOut":
        configuration = pause.configuration
        return cls(
            id=pause.id,
            local_pause_id=pause.local_pause_id,
            intervention_id=pause.intervention_id,
            origin=pause.origin,
            exercise_id=pause.exercise_id,
            pause_type=pause.pause_type,
            context_id=pause.context_id,
            state=pause.state,
            started_at=pause.started_at,
            effective_configuration=EffectiveConfigurationOut(
                sets=configuration.sets,
                repetitions=configuration.repetitions,
                active_seconds=configuration.active_seconds,
                rest_seconds=configuration.rest_seconds,
                estimated_duration_seconds=configuration.estimated_duration_seconds,
            ),
            estimated_duration_seconds=configuration.estimated_duration_seconds,
        )


class PauseResponse(BaseModel):
    data: PauseOut


class PauseListOut(BaseModel):
    data: list[PauseOut]
    pagination: PaginationOut
