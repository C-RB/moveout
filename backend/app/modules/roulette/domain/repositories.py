import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.modules.roulette.domain.entities import Spin


@dataclass(frozen=True)
class PreviousSpin:
    """Giro que ya se creó con el mismo event_id."""

    spin_id: uuid.UUID
    received_at: datetime
    same_request: bool  # misma intervención y mismo occurred_at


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
