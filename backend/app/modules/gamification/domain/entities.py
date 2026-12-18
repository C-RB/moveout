import uuid
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Trophy:

    id: uuid.UUID
    name: str
    rarity: str
    secret: bool
    condition: str
    target: int
    current: int
    unlocked_at: datetime | None

    @property
    def unlocked(self) -> bool:
        return self.unlocked_at is not None

    @property
    def hidden(self) -> bool:
        return self.secret and not self.unlocked


@dataclass(frozen=True)
class ChallengePeriod:
    start: datetime
    end: datetime
    time_zone: str


@dataclass(frozen=True)
class Challenge:
    id: uuid.UUID
    code: str
    name: str
    condition: str
    period: ChallengePeriod
    current: int
    target: int
    details: dict
    completed: bool
    completed_at: datetime | None


@dataclass(frozen=True)
class DesafioSemanalRegistrado:
    """Fila persistida de desafio_semanal unida a su definición de catálogo."""

    id: uuid.UUID
    user_id: uuid.UUID
    code: str
    week_start: date
    name: str
    condition: str
    target: int
    current: int
    completed: bool
    completed_at: datetime | None


@dataclass(frozen=True)
class PausaCompletadaRegistrada:
    pause_id: uuid.UUID
    result_id: uuid.UUID
    occurred_at: datetime
    intervention_id: uuid.UUID | None
    origin: str
    pause_type: str
    spin_id: uuid.UUID | None
    spin_outcome: str | None
    spin_pause_type: str | None
    spin_accepted: bool | None
    spin_discarded: bool | None
    spin_owner_ok: bool
    intervention_postponements: int | None
    intervention_has_postpone_event: bool


@dataclass(frozen=True)
class IntervencionRegistrada:
    id: uuid.UUID
    occurred_at: datetime
    state: str
    has_presented_delivery: bool
    has_failed_delivery: bool
    has_unknown_delivery: bool
    has_any_delivery: bool
    has_interaction_event: bool
    has_any_pause: bool


@dataclass(frozen=True)
class IntervencionDetectada:
    id: uuid.UUID
    occurred_at: datetime


@dataclass(frozen=True)
class EvidenciaRecepcion:
    intervencion_id: uuid.UUID
    occurred_at: datetime
    tipo: str  # POSITIVA | FALLIDA | INCIERTA
