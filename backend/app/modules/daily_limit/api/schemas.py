from datetime import date, datetime, time
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, field_serializer

from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues
from app.modules.daily_limit.application.rules_state_service import RulesState
from app.modules.daily_limit.domain.suggestion import Suggestion
from app.modules.rules.api.schemas import RuleOut
from app.shared.logical_day import Day


MAX_PACKAGE_LENGTH = 255
# Las columnas son smallint: un valor mayor fallaría en la base con un 500.
MAX_SMALLINT = 32767

PackageName = Annotated[StrictStr, Field(pattern=r"^[A-Za-z0-9_.]+$", max_length=MAX_PACKAGE_LENGTH)]
# time del contrato: HH:mm en 24 horas, sin segundos.
ResetTime = Annotated[StrictStr, Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]


class DailyLimitInput(BaseModel):
    """Cuerpo de PUT: los cinco campos son obligatorios. Los rangos los valida el dominio."""

    model_config = ConfigDict(extra="forbid")

    app_packages: list[PackageName]
    base_minutes: Annotated[StrictInt, Field(le=MAX_SMALLINT)]
    reset_time: ResetTime
    active_break_extensions_enabled: StrictBool
    max_daily_extensions: Annotated[StrictInt, Field(le=MAX_SMALLINT)]

    def to_values(self) -> DailyLimitValues:
        # Ordenadas como las devuelve la base, para comparar con lo guardado. Los duplicados se mantienen.
        return DailyLimitValues(
            app_packages=sorted(self.app_packages),
            base_minutes=self.base_minutes,
            reset_time=time.fromisoformat(self.reset_time),
            extensions_enabled=self.active_break_extensions_enabled,
            max_daily_extensions=self.max_daily_extensions,
        )


class DailyLimitConfigurationOut(BaseModel):
    app_packages: list[str]
    base_minutes: int
    reset_time: time
    active_break_extensions_enabled: bool
    max_daily_extensions: int

    @field_serializer("reset_time")
    def hora_sin_segundos(self, reset_time: time) -> str:
        return reset_time.strftime("%H:%M")  # el contrato usa HH:mm

    @classmethod
    def from_values(cls, values: DailyLimitValues) -> "DailyLimitConfigurationOut":
        return cls(
            app_packages=values.app_packages,
            base_minutes=values.base_minutes,
            reset_time=values.reset_time,
            active_break_extensions_enabled=values.extensions_enabled,
            max_daily_extensions=values.max_daily_extensions,
        )


class PendingLimitOut(BaseModel):
    configuration: DailyLimitConfigurationOut
    effective_from: datetime


class DailyLimitOut(DailyLimitConfigurationOut):
    version: int
    updated_at: datetime | None  # null mientras la persona no guarde su límite (versión 0)
    pending: PendingLimitOut | None

    @classmethod
    def from_limit(cls, limit: DailyLimit) -> "DailyLimitOut":
        pending = None
        if limit.pending is not None:
            pending = PendingLimitOut(
                configuration=DailyLimitConfigurationOut.from_values(limit.pending.values),
                effective_from=limit.pending.effective_from,
            )
        return cls(
            **DailyLimitConfigurationOut.from_values(limit.values).model_dump(),
            version=limit.version,
            updated_at=limit.updated_at,
            pending=pending,
        )


class DailyLimitResponse(BaseModel):
    data: DailyLimitOut


class SuggestionOut(BaseModel):
    suggested_minutes: int | None
    average_daily_seconds: int | None
    observed_days: int
    from_: datetime = Field(serialization_alias="from")
    to: datetime
    method: str
    reason: str | None

    @classmethod
    def from_suggestion(cls, suggestion: Suggestion) -> "SuggestionOut":
        return cls(
            suggested_minutes=suggestion.suggested_minutes,
            average_daily_seconds=suggestion.average_daily_seconds,
            observed_days=suggestion.observed_days,
            from_=suggestion.starts_at,
            to=suggestion.ends_at,
            method=suggestion.method,
            reason=suggestion.reason,
        )


class SuggestionResponse(BaseModel):
    data: SuggestionOut


class DayOut(BaseModel):
    logical_day: date
    starts_at: datetime
    ends_at: datetime
    time_zone: str
    reset_time: time

    @field_serializer("reset_time")
    def hora_sin_segundos(self, reset_time: time) -> str:
        return reset_time.strftime("%H:%M")

    @classmethod
    def from_day(cls, day: Day) -> "DayOut":
        return cls(
            logical_day=day.logical_day,
            starts_at=day.starts_at,
            ends_at=day.ends_at,
            time_zone=day.time_zone,
            reset_time=day.reset_time,
        )


class RulesStateOut(BaseModel):
    day: DayOut
    base_minutes: int
    extra_minutes: int
    effective_minutes: int
    used_seconds: int
    remaining_seconds: int
    extension_count: int
    max_daily_extensions: int
    compliant_days: int
    rules: list[RuleOut]

    @classmethod
    def from_state(cls, state: RulesState) -> "RulesStateOut":
        balance = state.balance
        return cls(
            day=DayOut.from_day(state.day),
            base_minutes=balance.base_minutes,
            extra_minutes=balance.extra_minutes,
            effective_minutes=balance.effective_minutes,
            used_seconds=balance.used_seconds,
            remaining_seconds=balance.remaining_seconds,
            extension_count=balance.extension_count,
            max_daily_extensions=balance.max_daily_extensions,
            compliant_days=state.compliant_days,
            rules=[RuleOut.from_rule(rule) for rule in state.rules],
        )


class RulesStateResponse(BaseModel):
    data: RulesStateOut
