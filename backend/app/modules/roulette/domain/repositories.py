import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from app.modules.interventions.domain.entities import Intervention, Reward, RewardDecision
from app.modules.roulette.domain.entities import Spin


@dataclass(frozen=True)
class PreviousSpin:
    """Giro o aceptación que ya se registró con el mismo event_id."""

    spin_id: uuid.UUID
    received_at: datetime
    same_request: bool  # misma operación, mismo destino y mismo occurred_at


class SpinRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def intervention_state(self, user_id: uuid.UUID, intervention_id: uuid.UUID) -> str | None:
        """Estado de la intervención, o None si no existe o es de otra persona."""

    def count(self, intervention_id: uuid.UUID) -> int: ...

    def discard_pending(self, intervention_id: uuid.UUID) -> None:
        """Descarta el giro anterior que no se aceptó."""

    def find_previous(
        self, user_id: uuid.UUID, event_id: uuid.UUID, intervention_id: uuid.UUID, occurred_at: datetime
    ) -> PreviousSpin | None:
        """None si el event_id es nuevo para esta persona."""

    def get(self, spin_id: uuid.UUID) -> Spin: ...

    def add(self, spin: Spin, user_id: uuid.UUID, event_id: uuid.UUID) -> None:
        """Guarda el giro y su event_id en la misma transacción."""

    def find_previous_acceptance(
        self, user_id: uuid.UUID, event_id: uuid.UUID, spin_id: uuid.UUID, occurred_at: datetime
    ) -> PreviousSpin | None: ...

    def record_acceptance(
        self, user_id: uuid.UUID, event_id: uuid.UUID, spin_id: uuid.UUID, occurred_at: datetime, received_at: datetime
    ) -> None: ...

    def find_owned(self, user_id: uuid.UUID, spin_id: uuid.UUID) -> Spin | None:
        """El giro, o None si no existe o su intervención es de otra persona."""

    def latest_id(self, intervention_id: uuid.UUID) -> uuid.UUID: ...

    def mark_accepted(self, spin_id: uuid.UUID) -> None: ...


class InterventionRepository(Protocol):
    def get(self, user_id: uuid.UUID, intervention_id: uuid.UUID) -> Intervention: ...

    def set_state(self, intervention_id: uuid.UUID, state: str) -> None: ...

    def has_decision(self, spin_id: uuid.UUID) -> bool: ...

    def decision_for(self, spin_id: uuid.UUID) -> RewardDecision:
        """La decisión que se tomó al aceptar el giro."""

    def add_reward(
        self, user_id: uuid.UUID, spin_id: uuid.UUID, operation_id: uuid.UUID, logical_day: date, minutes: int
    ) -> Reward:
        """Concede los minutos del premio; recompensa.giro_ruleta_id es UNIQUE: un giro, un premio."""

    def add_decision(
        self, user_id: uuid.UUID, intervention_id: uuid.UUID, spin_id: uuid.UUID, decision: RewardDecision
    ) -> None:
        """Una sola decisión por giro; queda en intervention.reward_decisions."""
