import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

InterventionState = Literal[
    "PENDING", "POSTPONED", "PAUSE_ACCEPTED", "PAUSE_COMPLETED",
    "IGNORED", "CANCELLED", "LIMITED", "PRIZE_ACCEPTED",
]
InterventionAction = Literal["ACCEPT_PAUSE", "POSTPONE", "IGNORE", "CANCEL", "LIMIT_APP"]
Level = Literal["SUAVE", "INSISTENCIA", "LIMITACION"]


@dataclass(frozen=True)
class InterventionEvent:
    user_id: uuid.UUID
    intervention_id: uuid.UUID
    event_id: uuid.UUID
    occurred_at: datetime
    action: InterventionAction
    applied_level: Level | None = None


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
    state: InterventionState
    postponements: int
    resume_at: datetime | None
    limited_until: datetime | None
    created_at: datetime
    reward_decisions: list[RewardDecision]
