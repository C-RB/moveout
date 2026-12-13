import uuid
from dataclasses import dataclass
from datetime import datetime, time
from typing import Protocol


@dataclass(frozen=True)
class UsageRow:
    occurred_at: datetime
    app_package: str
    usage_seconds: int
    openings: int
    session_seconds: float


@dataclass(frozen=True)
class MovementRow:
    occurred_at: datetime
    active_seconds: int


@dataclass(frozen=True)
class InterventionRow:
    occurred_at: datetime
    state: str
    postponements: int


@dataclass(frozen=True)
class ExtensionRow:
    occurred_at: datetime
    source: str
    minutes: int


@dataclass(frozen=True)
class CoverageRow:
    interval_start: datetime
    interval_end: datetime
    monitoring: str


class MetricsRepository(Protocol):
    def timezone_config(self, user_id: uuid.UUID) -> tuple[str, time]:
        """(zona_horaria, hora_reinicio); usa valores por defecto si no hay configuración."""

    def usage_rows(self, user_id: uuid.UUID, start: datetime, end: datetime) -> list[UsageRow]: ...

    def movement_rows(self, user_id: uuid.UUID, start: datetime, end: datetime) -> list[MovementRow]:
        """Segundos activos de los resultados COMPLETED."""

    def intervention_rows(
        self, user_id: uuid.UUID, start: datetime, end: datetime
    ) -> list[InterventionRow]: ...

    def extension_rows(
        self, user_id: uuid.UUID, start: datetime, end: datetime
    ) -> list[ExtensionRow]: ...

    def roulette_spins(self, user_id: uuid.UUID, start: datetime, end: datetime) -> int: ...

    def coverage_rows(
        self, user_id: uuid.UUID, start: datetime, end: datetime
    ) -> list[CoverageRow]: ...
