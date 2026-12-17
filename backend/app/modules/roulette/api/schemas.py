import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.roulette.domain.draw import PRIZE_PROBABILITY
from app.modules.roulette.application.acceptance_service import Acceptance
from app.modules.interventions.api.schemas import InterventionOut, RewardDecisionOut, RewardOut
from app.modules.roulette.domain.entities import Spin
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
