import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class CoverageEvent:
    """Intervalo en que el teléfono sabe si pudo o no vigilar una aplicación."""

    event_id: uuid.UUID
    user_id: uuid.UUID
    app_package: str
    interval_start: datetime
    interval_end: datetime
    monitoring: str
    reason: str | None
    config_version: int
    occurred_at: datetime


@dataclass(frozen=True)
class StoredCoverageEvent:
    event: CoverageEvent
    received_at: datetime
