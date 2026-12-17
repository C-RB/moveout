import uuid
from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    field_validator,
    model_validator,
)

from app.modules.contexts.domain.entities import Context, ContextEvent, ContextValues, Location
from app.shared.schemas import Instant, PaginationOut

# Valores del catálogo `tipo_actividad` (los mismos que usa `ejercicio.categoria`).
ContextActivityType = Literal[
    "ESTIRAMIENTO", "EJERCICIO_CORTO", "BAJO_IMPACTO", "DESCANSO_OCULAR", "CAMINATA"
]

MAX_NAME_LENGTH = 60
MAX_ICON_LENGTH = 40


class LocationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    radius_meters: StrictInt = Field(ge=1)

    @field_validator("latitude", "longitude", mode="before")
    @classmethod
    def reject_non_numeric(cls, value):
        # `float` en modo laxo convertiría "0" a 0.0; el contrato no admite texto.
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("must be a number")
        return value

    def to_domain(self) -> Location:
        return Location(**self.model_dump())


class LocationOut(BaseModel):
    latitude: float
    longitude: float
    radius_meters: int


class ContextInput(BaseModel):
    """Cuerpo de POST: todas las propiedades son obligatorias (location admite null)."""

    model_config = ConfigDict(extra="forbid")

    operation_id: uuid.UUID
    name: StrictStr = Field(max_length=MAX_NAME_LENGTH)
    icon: StrictStr = Field(max_length=MAX_ICON_LENGTH)
    location: LocationIn | None
    auto_activation: StrictBool
    allowed_activity_types: list[ContextActivityType]

    def to_values(self) -> ContextValues:
        return ContextValues(
            name=self.name,
            icon=self.icon,
            location=self.location.to_domain() if self.location is not None else None,
            auto_activation=self.auto_activation,
            allowed_activity_types=sorted(self.allowed_activity_types),
        )


class ContextPatch(BaseModel):
    """Cuerpo de PATCH: subconjunto no vacío de ContextInput."""

    model_config = ConfigDict(extra="forbid")

    name: StrictStr | None = Field(default=None, max_length=MAX_NAME_LENGTH)
    icon: StrictStr | None = Field(default=None, max_length=MAX_ICON_LENGTH)
    location: LocationIn | None = None
    auto_activation: StrictBool | None = None
    allowed_activity_types: list[ContextActivityType] | None = None

    @model_validator(mode="after")
    def require_non_empty(self) -> "ContextPatch":
        if not self.model_fields_set:
            raise ValueError("send at least one field")
        return self

    def to_changes(self) -> dict:
        changes = {}
        for field in self.model_fields_set:
            value = getattr(self, field)
            if field == "location":
                value = value.to_domain().normalizada() if value is not None else None
            elif field == "allowed_activity_types" and value is not None:
                value = sorted(value)
            changes[field] = value
        return changes


class ContextOut(BaseModel):
    id: uuid.UUID
    name: str
    icon: str
    location: LocationOut | None
    auto_activation: bool
    allowed_activity_types: list[str]
    version: int
    updated_at: datetime

    @classmethod
    def from_context(cls, context: Context) -> "ContextOut":
        values = context.values
        return cls(
            id=context.id,
            name=values.name,
            icon=values.icon,
            location=LocationOut(
                latitude=values.location.latitude,
                longitude=values.location.longitude,
                radius_meters=values.location.radius_meters,
            )
            if values.location is not None
            else None,
            auto_activation=values.auto_activation,
            allowed_activity_types=values.allowed_activity_types,
            version=context.version,
            updated_at=context.updated_at,
        )


class ContextResponse(BaseModel):
    data: ContextOut


class ContextListOut(BaseModel):
    data: list[ContextOut]
    pagination: PaginationOut


class ActiveContextOut(BaseModel):
    context_id: uuid.UUID | None
    source: str | None
    occurred_at: datetime | None


class ActiveContextResponse(BaseModel):
    data: ActiveContextOut


class ContextEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: uuid.UUID
    occurred_at: Instant
    context_id: uuid.UUID | None
    source: Literal["MANUAL", "LOCATION"]

    def to_event(self, user_id: uuid.UUID) -> ContextEvent:
        return ContextEvent(user_id=user_id, **self.model_dump())
