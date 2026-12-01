"""Forma JSON del evento de cobertura, según los contratos."""
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, ValidationInfo, field_validator

from app.modules.usage.domain.entities import CoverageEvent
from app.shared.schemas import Instant

# Topes de la base: sobrepasarlos daría un error interno en vez de un 422.
MAX_PACKAGE_LENGTH = 255
MAX_INTEGER = 2**31 - 1
MAX_REASON_LENGTH = 500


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
