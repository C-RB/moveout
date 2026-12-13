import uuid
from datetime import datetime
from typing import Protocol

from app.modules.usage.domain.entities import CoverageEvent, StoredCoverageEvent


class CoverageRepository(Protocol):
    def add(self, event: CoverageEvent) -> datetime | None:
        """Fecha de recepción, o None si el `event_id` ya estaba registrado."""

    def get(self, event_id: uuid.UUID) -> StoredCoverageEvent: ...
