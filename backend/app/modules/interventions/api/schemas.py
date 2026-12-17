import re
import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, with_config
from typing_extensions import NotRequired, TypedDict

from app.modules.interventions.domain.entities import (
    Intervention, InterventionAction, InterventionState, Level, Reward, RewardDecision,
)
from app.shared.schemas import AckOut, InstantEstricto, PaginationOut


def _validar_uuid(valor: object) -> str:
    if not isinstance(valor, str) or not re.fullmatch(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", valor):
        raise ValueError("El UUID debe tener formato 8-4-4-4-12")
    return valor


UUIDContrato = Annotated[uuid.UUID, BeforeValidator(_validar_uuid)]


@with_config(ConfigDict(extra="forbid"))
class InterventionEventIn(TypedDict):
    event_id: UUIDContrato
    occurred_at: InstantEstricto
    action: InterventionAction
    applied_level: NotRequired[Level]


class RewardOut(BaseModel):
    id: uuid.UUID
    source: Literal["PAUSA_ACTIVA", "RULETA"]
    source_id: uuid.UUID
    logical_day: date
    minutes: int
    granted_at: datetime

    @classmethod
    def from_reward(cls, reward: Reward) -> "RewardOut":
        return cls(
            id=reward.id,
            source=reward.source,
            source_id=reward.source_id,
            logical_day=reward.logical_day,
            minutes=reward.minutes,
            granted_at=reward.granted_at.astimezone(UTC),
        )


class RewardDecisionOut(BaseModel):
    granted: bool
    reason: Literal["GRANTED", "DAILY_CAP", "NOT_ELIGIBLE", "DUPLICATE", "PENDING_DEPENDENCY"]
    reward: RewardOut | None

    @classmethod
    def from_decision(cls, decision: RewardDecision) -> "RewardDecisionOut":
        reward = RewardOut.from_reward(decision.reward) if decision.reward else None
        return cls(granted=decision.granted, reason=decision.reason, reward=reward)


class InterventionOut(BaseModel):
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
    reward_decisions: list[RewardDecisionOut]

    @classmethod
    def from_intervention(cls, intervention: Intervention) -> "InterventionOut":
        return cls(
            id=intervention.id,
            usage_event_id=intervention.usage_event_id,
            app_package=intervention.app_package,
            matched_rule_ids=intervention.matched_rule_ids,
            daily_limit_triggered=intervention.daily_limit_triggered,
            requested_level=intervention.requested_level,
            applied_level=intervention.applied_level,
            state=intervention.state,
            postponements=intervention.postponements,
            resume_at=intervention.resume_at.astimezone(UTC) if intervention.resume_at else None,
            limited_until=intervention.limited_until.astimezone(UTC) if intervention.limited_until else None,
            created_at=intervention.created_at.astimezone(UTC),
            reward_decisions=[RewardDecisionOut.from_decision(d) for d in intervention.reward_decisions],
        )


class InterventionResponse(BaseModel):
    data: InterventionOut


class InterventionEventOut(BaseModel):
    ack: AckOut
    intervention: InterventionOut


class InterventionEventResponse(BaseModel):
    data: InterventionEventOut


class InterventionListOut(BaseModel):
    data: list[InterventionOut]
    pagination: PaginationOut


class ErrorOut(BaseModel):
    code: str
    message: str
    details: list[dict]
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorOut
