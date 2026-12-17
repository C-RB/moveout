import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.modules.roulette.domain.draw import PRIZE_PROBABILITY
from app.modules.roulette.application.acceptance_service import Acceptance
from app.modules.roulette.domain.entities import Intervention, Reward, RewardDecision, Spin
from app.shared.acknowledgement import Acknowledgement
from app.shared.schemas import AckOut, Instant


class SpinRequest(BaseModel):
    """El cliente solo pide el giro: nunca envía el resultado ni el multiplicador."""

    model_config = ConfigDict(extra="forbid")

    event_id: uuid.UUID
    occurred_at: Instant


class SpinOut(BaseModel):
    id: uuid.UUID
    intervention_id: uuid.UUID
    index: int
    multiplier: int
    outcome: str
    pause_type: str | None
    minutes: int | None
    occurred_at: datetime
    validated_at: datetime
    accepted: bool
    prize_probability: float

    @classmethod
    def from_spin(cls, spin: Spin) -> "SpinOut":
        draw = spin.draw
        return cls(
            id=spin.id,
            intervention_id=spin.intervention_id,
            index=draw.index,
            multiplier=draw.multiplier,
            outcome=draw.outcome,
            pause_type=draw.pause_type,
            minutes=draw.minutes,
            occurred_at=spin.occurred_at,
            validated_at=spin.validated_at,
            accepted=spin.accepted,
            prize_probability=PRIZE_PROBABILITY,
        )


class SpinResultOut(BaseModel):
    spin: SpinOut
    ack: AckOut


class SpinResponse(BaseModel):
    data: SpinResultOut

    @classmethod
    def build(cls, spin: Spin, ack: Acknowledgement) -> "SpinResponse":
        return cls(data=SpinResultOut(spin=SpinOut.from_spin(spin), ack=AckOut.from_acknowledgement(ack)))


class AcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: uuid.UUID
    occurred_at: Instant


class RewardOut(BaseModel):
    id: uuid.UUID
    source: str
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
            granted_at=reward.granted_at,
        )


class RewardDecisionOut(BaseModel):
    granted: bool
    reason: str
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
    state: str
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
            resume_at=intervention.resume_at,
            limited_until=intervention.limited_until,
            created_at=intervention.created_at,
            reward_decisions=[RewardDecisionOut.from_decision(d) for d in intervention.reward_decisions],
        )


class AcceptanceOut(BaseModel):
    ack: AckOut
    spin: SpinOut
    reward_decision: RewardDecisionOut
    intervention: InterventionOut


class AcceptanceResponse(BaseModel):
    data: AcceptanceOut

    @classmethod
    def build(cls, acceptance: Acceptance) -> "AcceptanceResponse":
        return cls(
            data=AcceptanceOut(
                ack=AckOut.from_acknowledgement(acceptance.ack),
                spin=SpinOut.from_spin(acceptance.spin),
                reward_decision=RewardDecisionOut.from_decision(acceptance.decision),
                intervention=InterventionOut.from_intervention(acceptance.intervention),
            )
        )
