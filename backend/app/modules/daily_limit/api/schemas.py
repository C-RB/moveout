from datetime import datetime, time

from pydantic import BaseModel, field_serializer

from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues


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
