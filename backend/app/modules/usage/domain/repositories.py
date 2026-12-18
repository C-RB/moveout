import uuid
from datetime import date, datetime
from typing import Protocol

from app.modules.usage.domain.entities import CoverageEvent, EventoUso, StoredCoverageEvent, UsageEvent, UsoRegistrado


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


class RepositorioLoteUso(Protocol):
    def bloquear(self, usuario: uuid.UUID) -> datetime: ...
    def registrados(self, usuario: uuid.UUID, ids: set[uuid.UUID], locales: set[uuid.UUID]) -> list[UsoRegistrado]: ...
    def historial(
        self, usuario: uuid.UUID, apps: set[str], largas: set[str], descanso: int,
        desde: datetime, hasta: datetime,
    ) -> list[EventoUso]: ...
    def recompensas(
        self, usuario: uuid.UUID, dias: set[date], hasta: datetime,
    ) -> dict[date, list[tuple[datetime, int]]]: ...
    def activas(self, usuario: uuid.UUID, apps: set[str]) -> tuple[set[str], dict[str, datetime]]: ...
    def guardar(
        self, usuario: uuid.UUID, recepcion: datetime, eventos: list[tuple[EventoUso, dict]],
        intervenciones: list[tuple[uuid.UUID, uuid.UUID, bool, str, list[uuid.UUID]]],
    ) -> None: ...
