import uuid
from dataclasses import asdict
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_serializer, model_validator

from app.modules.interventions.api.schemas import RewardDecisionOut
from app.modules.pauses.application.servicio_resultados import RespuestaResultado
from app.modules.pauses.domain.entities import Pause, PauseRequest
from app.modules.pauses.domain.resultados import Adaptacion, ResultadoPausa
from app.shared.schemas import AckOut, Instant, PaginationOut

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
# Las columnas de conteo son smallint.
MAX_CONTEO = 2**15 - 1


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
        # El giro pertenece a una intervención y la pausa debe nombrarla.
        if self.spin_id is not None and self.intervention_id is None:
            raise ValueError("spin_id requires intervention_id")
        return self

    def to_request(self, user_id: uuid.UUID) -> PauseRequest:
        return PauseRequest(user_id=user_id, **self.model_dump())


class EffectiveConfigurationOut(BaseModel):
    sets: int
    repetitions: int | None
    active_seconds: int | None
    rest_seconds: int
    estimated_duration_seconds: int


class PauseOut(BaseModel):
    @model_serializer(mode="wrap")
    def omitir_giro_ausente(self, serializar):
        # spin_id es opcional en el contrato: sin giro no aparece, ni siquiera como null.
        datos = serializar(self)
        if datos.get("spin_id") is None:
            datos.pop("spin_id", None)
        return datos

    id: uuid.UUID
    local_pause_id: uuid.UUID
    intervention_id: uuid.UUID | None
    origin: str
    exercise_id: uuid.UUID
    spin_id: uuid.UUID | None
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
            spin_id=pause.spin_id,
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


class ResultadoPausaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: uuid.UUID
    occurred_at: Instant
    method: Literal["MANUAL", "MEDIAPIPE"]
    outcome: Literal["COMPLETED", "ABANDONED", "CANCELLED", "NO_DETECTION", "TECHNICAL_ERROR"]
    repetitions_counted: StrictInt = Field(ge=0, le=MAX_CONTEO)
    sets_completed: StrictInt = Field(ge=0, le=MAX_CONTEO)
    active_seconds: StrictInt = Field(ge=0, le=MAX_CONTEO)
    activity_fulfilled: StrictBool

    @model_validator(mode="after")
    def exigir_cumplimiento_coherente(self):
        if self.outcome == "COMPLETED" and not self.activity_fulfilled:
            raise ValueError("COMPLETED requires activity_fulfilled=true")
        if self.outcome in ("NO_DETECTION", "TECHNICAL_ERROR") and self.activity_fulfilled:
            raise ValueError("a detection failure cannot fulfill the activity")
        return self

    def a_resultado(self, pausa_id: uuid.UUID) -> ResultadoPausa:
        return ResultadoPausa(
            event_id=self.event_id,
            pausa_id=pausa_id,
            occurred_at=self.occurred_at,
            metodo=self.method,
            desenlace=self.outcome,
            repeticiones_contadas=self.repetitions_counted,
            series_completadas=self.sets_completed,
            segundos_activos=self.active_seconds,
            actividad_cumplida=self.activity_fulfilled,
        )


class AdaptacionOut(BaseModel):
    observations: int
    compliance_rate: float | None
    decision: Literal["INCREASE", "MAINTAIN", "DECREASE"]
    reason: str

    @classmethod
    def desde_adaptacion(cls, adaptacion: Adaptacion) -> "AdaptacionOut":
        return cls(**asdict(adaptacion))


class ResultadoPausaOut(BaseModel):
    ack: AckOut
    pause: PauseOut
    reward_decision: RewardDecisionOut
    adaptation: AdaptacionOut

    @classmethod
    def desde_respuesta(cls, respuesta: RespuestaResultado) -> "ResultadoPausaOut":
        return cls(
            ack=AckOut.from_acknowledgement(respuesta.ack),
            pause=PauseOut.from_pause(respuesta.pausa),
            reward_decision=RewardDecisionOut.from_decision(respuesta.decision),
            adaptation=AdaptacionOut.desde_adaptacion(respuesta.adaptacion),
        )


class ResultadoPausaResponse(BaseModel):
    data: ResultadoPausaOut
