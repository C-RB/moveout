import uuid
from datetime import datetime
from typing import Protocol

from app.modules.pauses.domain.entities import GiroDePausa, Pause


class PauseRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def operation_exists(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> bool: ...

    def get_by_operation(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> Pause | None: ...

    def get_by_local_id(self, user_id: uuid.UUID, local_pause_id: uuid.UUID) -> Pause | None: ...

    def get(self, user_id: uuid.UUID, pause_id: uuid.UUID) -> Pause | None: ...

    def find(
        self,
        user_id: uuid.UUID,
        started_from: datetime,
        started_before: datetime,
        state: str | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Pause]:
        """De la más reciente a la más antigua."""

    def add(self, pause: Pause, operation_id: uuid.UUID) -> None: ...

    def cambiar_estado(self, pause_id: uuid.UUID, state: str) -> None: ...


class InterventionReader(Protocol):
    """Solo lectura: las intervenciones las administra otro módulo."""

    def state_of(self, user_id: uuid.UUID, intervention_id: uuid.UUID) -> str | None: ...


class LectorGiros(Protocol):
    """Solo lectura: los giros los administra la ruleta."""

    def buscar(self, user_id: uuid.UUID, spin_id: uuid.UUID) -> GiroDePausa | None:
        """None si no existe o su intervención es de otra persona."""
