import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.modules.roulette.application.spin_service import SPINNABLE_STATES, utc_now
from app.modules.roulette.domain.draw import ACTIVITY
from app.modules.roulette.domain.entities import Intervention, RewardDecision, Spin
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
        commit: Callable[[], None],
        now: Callable[[], datetime] = utc_now,
    ):
        self._spins = spins
        self._interventions = interventions
        self._commit = commit
        self._now = now

    def accept(self, user_id: uuid.UUID, spin_id: uuid.UUID, event_id: uuid.UUID) -> Acceptance:
        self._spins.lock_user(user_id)
        spin = self._spins.find_owned(user_id, spin_id)
        if spin is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        self._require_acceptable(spin)

        if spin.draw.outcome != ACTIVITY:
            # TIME_PRIZE necesita el cupo diario compartido: se habilita en el siguiente paso.
            raise ApiError(409, "INVALID_STATE")
        decision = ACTIVITY_DECISION
        self._spins.mark_accepted(spin.id)
        # Luego el cliente crea la pausa con POST /pauses y este spin_id.
        self._interventions.set_state(spin.intervention_id, "PAUSE_ACCEPTED")
        self._interventions.add_decision(user_id, spin.intervention_id, spin.id, decision)
        received_at = self._now()
        self._commit()

        return Acceptance(
            ack=Acknowledgement(event_id, "ACCEPTED", received_at),
            spin=self._spins.get(spin.id),
            decision=decision,
            intervention=self._interventions.get(spin.intervention_id),
        )

    def _require_acceptable(self, spin: Spin) -> None:
        """Solo el último giro, no descartado ni aceptado, de una intervención todavía abierta."""
        intervention = self._interventions.get(spin.intervention_id)
        latest = self._spins.latest_id(spin.intervention_id) == spin.id
        if spin.discarded or spin.accepted or not latest or intervention.state not in SPINNABLE_STATES:
            raise ApiError(409, "INVALID_STATE")
