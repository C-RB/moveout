import uuid
from dataclasses import dataclass
from datetime import date, datetime

from app.modules.roulette.domain.draw import Draw


@dataclass(frozen=True)
class Spin:
    id: uuid.UUID
    intervention_id: uuid.UUID
    draw: Draw
    occurred_at: datetime  # cuándo lo pidió el cliente
    validated_at: datetime  # cuándo lo sorteó el backend
    accepted: bool
    discarded: bool


@dataclass(frozen=True)
class Reward:
    id: uuid.UUID
    source: str  # PAUSA_ACTIVA | RULETA
    source_id: uuid.UUID  # el giro o la pausa que lo originó
    logical_day: date
    minutes: int
    granted_at: datetime


@dataclass(frozen=True)
class RewardDecision:
    reason: str  # GRANTED | DAILY_CAP | NOT_ELIGIBLE | DUPLICATE | PENDING_DEPENDENCY
    reward: Reward | None

    @property
    def granted(self) -> bool:
        return self.reason == "GRANTED"


@dataclass(frozen=True)
class Intervention:
    id: uuid.UUID
    usage_event_id: uuid.UUID
    app_package: str
    matched_rule_ids: list[uuid.UUID]
    daily_limit_triggered: bool
    requested_level: str
    applied_level: str
    state: str
    postponements: int
    resume_at: datetime | None
    limited_until: datetime | None
    created_at: datetime
    reward_decisions: list[RewardDecision]
