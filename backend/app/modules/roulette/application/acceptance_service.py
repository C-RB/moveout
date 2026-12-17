import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.modules.daily_limit.application.daily_quota import DailyQuota
from app.modules.roulette.application.spin_service import SPINNABLE_STATES, utc_now
from app.modules.roulette.domain.draw import ACTIVITY
from app.modules.interventions.domain.entities import Intervention, RewardDecision
from app.modules.roulette.domain.entities import Spin
from app.modules.roulette.domain.repositories import InterventionRepository, SpinRepository
from app.shared.acknowledgement import Acknowledgement
from app.shared.errors import ApiError

# Una actividad no concede minutos: el tiempo extra solo sale del premio raro o de una pausa calificable.
ACTIVITY_DECISION = RewardDecision(reason="NOT_ELIGIBLE", reward=None)


@dataclass(frozen=True)
class Acceptance:
    ack: Acknowledgement
    spin: Spin
    decision: RewardDecision
    intervention: Intervention


class AcceptanceService:
    def __init__(
        self,
        spins: SpinRepository,
        interventions: InterventionRepository,
        quota: DailyQuota,
        commit: Callable[[], None],
        now: Callable[[], datetime] = utc_now,
    ):
        self._spins = spins
        self._interventions = interventions
        self._quota = quota
        self._commit = commit
        self._now = now

    def accept(
        self, user_id: uuid.UUID, spin_id: uuid.UUID, event_id: uuid.UUID, occurred_at: datetime
    ) -> Acceptance:
        # El bloqueo también cubre la concurrencia sobre el mismo giro: no se duplican minutos.
        self._spins.lock_user(user_id)

        # Un reintento devuelve la decisión original, aunque el cupo o la intervención hayan cambiado.
        previous = self._spins.find_previous_acceptance(user_id, event_id, spin_id, occurred_at)
        if previous is not None:
            if not previous.same_request:
                raise ApiError(409, "IDEMPOTENCY_CONFLICT")
            return self._acceptance(
                user_id,
                Acknowledgement(event_id, "DUPLICATE", previous.received_at),
                previous.spin_id,
                self._interventions.decision_for(previous.spin_id),
            )

        spin = self._spins.find_owned(user_id, spin_id)
        if spin is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        self._require_acceptable(user_id, spin)

        received_at = self._now()
        if spin.draw.outcome == ACTIVITY:
            decision = ACTIVITY_DECISION
            self._spins.mark_accepted(spin.id)
            # Luego el cliente crea la pausa con POST /pauses y este spin_id.
            self._interventions.set_state(spin.intervention_id, "PAUSE_ACCEPTED")
        else:
            decision = self._decide_prize(user_id, spin, event_id, received_at)
        self._interventions.add_decision(user_id, spin.intervention_id, spin.id, decision)
        self._spins.record_acceptance(user_id, event_id, spin.id, occurred_at, received_at)
        self._commit()
        return self._acceptance(user_id, Acknowledgement(event_id, "ACCEPTED", received_at), spin.id, decision)

    def _acceptance(
        self, user_id: uuid.UUID, ack: Acknowledgement, spin_id: uuid.UUID, decision: RewardDecision
    ) -> Acceptance:
        spin = self._spins.get(spin_id)
        return Acceptance(
            ack=ack,
            spin=spin,
            decision=decision,
            intervention=self._interventions.get(user_id, spin.intervention_id),
        )

    def _decide_prize(
        self, user_id: uuid.UUID, spin: Spin, event_id: uuid.UUID, now: datetime
    ) -> RewardDecision:
        """Ruleta y pausas comparten el máximo diario; el bloqueo del usuario evita pasarse."""
        quota = self._quota.today(user_id, now)
        if quota.balance.extensions_left == 0:
            # Sin cupo no se concede nada, pero la persona aún puede elegir una pausa.
            return RewardDecision(reason="DAILY_CAP", reward=None)
        reward = self._interventions.add_reward(
            user_id, spin.id, event_id, quota.day.logical_day, spin.draw.minutes
        )
        self._spins.mark_accepted(spin.id)
        self._interventions.set_state(spin.intervention_id, "PRIZE_ACCEPTED")
        return RewardDecision(reason="GRANTED", reward=reward)

    def _require_acceptable(self, user_id: uuid.UUID, spin: Spin) -> None:
        """Solo el último giro, sin decisión previa ni descartado, de una intervención todavía abierta.

        Un premio rechazado por DAILY_CAP no queda aceptado, pero ya tiene su decisión.
        """
        intervention = self._interventions.get(user_id, spin.intervention_id)
        latest = self._spins.latest_id(spin.intervention_id) == spin.id
        decided = spin.accepted or self._interventions.has_decision(spin.id)
        if spin.discarded or decided or not latest or intervention.state not in SPINNABLE_STATES:
            raise ApiError(409, "INVALID_STATE")
