import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Location:
    latitude: float
    longitude: float
    radius_meters: int


@dataclass(frozen=True)
class ContextValues:
    name: str
    icon: str
    location: Location | None
    auto_activation: bool
    allowed_activity_types: list[str]


@dataclass(frozen=True)
class Context:
    id: uuid.UUID
    user_id: uuid.UUID
    values: ContextValues
    version: int
    updated_at: datetime

    def was_created_by(self, values: ContextValues) -> bool:
        return self.values == values


@dataclass(frozen=True)
class ActiveContext:
    """La selección vigente; todo en None cuando no hay ninguna."""

    context_id: uuid.UUID | None
    source: str | None
    occurred_at: datetime | None


@dataclass(frozen=True)
class ContextEvent:
    user_id: uuid.UUID
    event_id: uuid.UUID
    occurred_at: datetime
    context_id: uuid.UUID | None
    source: str  # "MANUAL" | "LOCATION"


@dataclass(frozen=True)
class StoredContextEvent:
    """El evento vigente guardado en `contexto_activo`, con su fecha de recepción."""

    event_id: uuid.UUID
    context_id: uuid.UUID | None
    source: str
    occurred_at: datetime
    received_at: datetime
