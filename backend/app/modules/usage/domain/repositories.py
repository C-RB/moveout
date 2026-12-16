import uuid
from datetime import datetime
from typing import Protocol

from app.modules.usage.domain.entities import CoverageEvent, StoredCoverageEvent, UsageEvent


class CoverageRepository(Protocol):
    def add(self, event: CoverageEvent) -> datetime | None:
        """Fecha de recepción, o None si el `event_id` ya estaba registrado."""

    def get(self, event_id: uuid.UUID) -> StoredCoverageEvent: ...


class RepositorioHistorialUso(Protocol):
    def buscar(
        self,
        usuario_id: uuid.UUID,
        desde: datetime,
        hasta: datetime,
        paquete: str | None,
        posicion: tuple[datetime, uuid.UUID] | None,
        limite: int,
    ) -> list[UsageEvent]: ...
