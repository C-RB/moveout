import re
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, ValidationInfo, field_serializer, field_validator

from app.modules.usage.domain.entities import CoverageEvent, UsageEvent
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.shared.schemas import Instant, PaginationOut

# Topes de la base: sobrepasarlos daría un error interno en vez de un 422.
MAX_PACKAGE_LENGTH = 255
MAX_INTEGER = 2**31 - 1
MAX_REASON_LENGTH = 500
PATRON_PAQUETE_ANDROID = r"^(?:android|[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+)$"


class CoverageEventIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: uuid.UUID
    occurred_at: Instant
    interval_start: Instant
    interval_end: Instant
    app_package: StrictStr = Field(pattern=r"^[A-Za-z0-9_.]+$", max_length=MAX_PACKAGE_LENGTH)
    monitoring: Literal["AVAILABLE", "UNAVAILABLE"]
    # Opcional, pero el contrato no admite enviarlo como null.
    reason: StrictStr = Field(default=None, pattern=r"^[^\x00]*$", max_length=MAX_REASON_LENGTH)
    config_version: StrictInt = Field(ge=1, le=MAX_INTEGER)

    @field_validator("interval_end")
    @classmethod
    def end_after_start(cls, interval_end, info: ValidationInfo):
        start = info.data.get("interval_start")
        if start is not None and interval_end <= start:
            raise ValueError("must be after interval_start")
        return interval_end

    def to_event(self, user_id: uuid.UUID) -> CoverageEvent:
        return CoverageEvent(user_id=user_id, **self.model_dump())


class FiltrosHistorialUso(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    desde: Instant = Field(alias="from")
    hasta: Instant = Field(alias="to")
    app_package: str | None = Field(
        default=None,
        pattern=PATRON_PAQUETE_ANDROID,
        description="Identificador de aplicación de Android o paquete del sistema `android`.",
    )
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT)
    cursor: str | None = None

    @field_validator("limit", mode="before")
    @classmethod
    def validar_entero(cls, valor: object) -> object:
        if isinstance(valor, str) and not re.fullmatch(r"[+-]?[0-9]+", valor):
            raise ValueError("El límite debe ser un entero sin decimales")
        return valor


class UsageEventOut(BaseModel):
    event_id: uuid.UUID
    occurred_at: datetime
    app_package: str
    session_started_at: datetime
    session_ended_at: datetime
    usage_seconds: int
    openings: int
    config_version: int
    received_at: datetime
    local_intervention_id: uuid.UUID = Field(default=None)

    @field_serializer("occurred_at", "session_started_at", "session_ended_at", "received_at")
    def serializar_en_utc(self, instante: datetime) -> datetime:
        return instante.astimezone(UTC)

    @classmethod
    def desde_evento(cls, evento: UsageEvent) -> "UsageEventOut":
        datos = asdict(evento)
        if evento.local_intervention_id is None:
            del datos["local_intervention_id"]
        return cls(**datos)


class HistorialUsoOut(BaseModel):
    data: list[UsageEventOut]
    pagination: PaginationOut


class PromedioAplicacionOut(BaseModel):
    app_package: str
    average_daily_seconds: float
    observed_days: int
    coverage: Literal["COMPLETE", "PARTIAL", "UNKNOWN"]

    @field_serializer("average_daily_seconds")
    def publicar_numero(self, valor: float) -> float:
        return int(valor) if valor.is_integer() else valor


class PromediosSemanalesDataOut(BaseModel):
    from_: datetime = Field(serialization_alias="from")
    to: datetime
    apps: list[PromedioAplicacionOut]

    @field_serializer("from_", "to")
    def serializar_en_utc(self, instante: datetime) -> datetime:
        return instante.astimezone(UTC)


class PromediosSemanalesResponse(BaseModel):
    data: PromediosSemanalesDataOut
