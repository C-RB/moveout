from datetime import datetime, time

from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues

# Igual que metrics: sin configuración guardada se asume la zona de Chile.
DEFAULT_TIME_ZONE = "America/Santiago"

DEFAULT_VALUES = DailyLimitValues(
    app_packages=[],
    base_minutes=60,
    reset_time=time(0, 0),
    extensions_enabled=True,
    max_daily_extensions=2,
)


def default_daily_limit() -> DailyLimit:
    """La versión 0 indica que la persona aún no guardó su límite: el primer PUT usa If-Match "0"."""
    return DailyLimit(values=DEFAULT_VALUES, version=0, updated_at=None, pending=None)


def effective_values(limit: DailyLimit | None, now: datetime) -> DailyLimitValues:
    """La configuración que rige en `now`, contando una pendiente que ya debía regir. No escribe nada."""
    if limit is None:
        return DEFAULT_VALUES
    if limit.pending is not None and limit.pending.effective_from <= now:
        return limit.pending.values
    return limit.values


# minutos_base es smallint con CHECK 1..1440 en la base: un día no tiene más minutos.
MAX_BASE_MINUTES = 1440


def find_limit_problems(values: DailyLimitValues) -> list[dict]:
    problems = []

    def reject(field: str, issue: str) -> None:
        problems.append({"field": field, "issue": issue})

    if not values.app_packages:
        reject("app_packages", "empty")
    if len(set(values.app_packages)) != len(values.app_packages):
        reject("app_packages", "duplicated")
    if values.base_minutes < 1:
        reject("base_minutes", "too_small")
    elif values.base_minutes > MAX_BASE_MINUTES:
        reject("base_minutes", "too_large")
    if values.max_daily_extensions < 0:
        reject("max_daily_extensions", "too_small")
    return problems
