import uuid
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal


def _normalizar_coordenada(valor: float) -> float:
    return float(Decimal(str(valor)).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Location:
    latitude: float
    longitude: float
    radius_meters: int

    def normalizada(self) -> "Location":
        return Location(
            _normalizar_coordenada(self.latitude),
            _normalizar_coordenada(self.longitude),
            self.radius_meters,
        )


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
