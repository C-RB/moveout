import uuid
from typing import Protocol

from app.modules.roulette.domain.entities import Spin


class SpinRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def intervention_state(self, user_id: uuid.UUID, intervention_id: uuid.UUID) -> str | None:
        """Estado de la intervención, o None si no existe o es de otra persona."""

    def count(self, intervention_id: uuid.UUID) -> int: ...

    def discard_pending(self, intervention_id: uuid.UUID) -> None:
        """Descarta el giro anterior que no se aceptó."""

    def add(self, spin: Spin) -> None: ...
