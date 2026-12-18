from dataclasses import dataclass
from datetime import datetime, time


@dataclass(frozen=True)
class DailyLimitValues:
    app_packages: list[str]
    base_minutes: int
    reset_time: time
    extensions_enabled: bool
    max_daily_extensions: int  # D08: concesiones, no minutos


@dataclass(frozen=True)
class PendingLimit:
    values: DailyLimitValues
    effective_from: datetime


@dataclass(frozen=True)
class DailyLimit:
    values: DailyLimitValues  # la configuración vigente
    version: int
    updated_at: datetime | None
    pending: PendingLimit | None
    effective_from: datetime | None = None
