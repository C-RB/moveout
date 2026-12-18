import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.shared.acknowledgement import Acknowledgement


@dataclass(frozen=True)
class CoverageEvent:

    event_id: uuid.UUID
    user_id: uuid.UUID
    app_package: str
    interval_start: datetime
    interval_end: datetime
    monitoring: str
    reason: str | None
    config_version: int
    occurred_at: datetime


@dataclass(frozen=True)
class StoredCoverageEvent:
    event: CoverageEvent
    received_at: datetime


@dataclass(frozen=True)
class EventoUso:
    event_id: uuid.UUID
    occurred_at: datetime
    app_package: str
    session_started_at: datetime
    session_ended_at: datetime
    usage_seconds: int
    openings: int
    config_version: int
    local_intervention_id: uuid.UUID | None


@dataclass(frozen=True)
class UsageEvent(EventoUso):
    received_at: datetime


@dataclass(frozen=True)
class UsoRegistrado:
    evento: EventoUso
    recepcion: datetime
    intervencion: uuid.UUID | None
    reconciliado: bool


@dataclass(frozen=True)
class ResultadoUso:
    event_id: uuid.UUID
    status: Literal["ACCEPTED", "DUPLICATE", "REJECTED"]
    local_intervention_id: uuid.UUID | None = None
    intervention_id: uuid.UUID | None = None
    ack: Acknowledgement | None = None
    codigo: str | None = None
    campo: str | None = None
