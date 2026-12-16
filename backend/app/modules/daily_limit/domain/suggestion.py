"""D09: límite sugerido a partir de la última semana observada. Solo sugiere; no aplica nada."""
from dataclasses import dataclass
from datetime import datetime

from app.modules.daily_limit.domain.rules import MAX_BASE_MINUTES

METHOD = "MEAN_LAST_7_DAYS"
OBSERVED_DAYS = 7
INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


@dataclass(frozen=True)
class Suggestion:
    suggested_minutes: int | None
    average_daily_seconds: int | None
    observed_days: int
    starts_at: datetime
    ends_at: datetime
    method: str
    reason: str | None


@dataclass(frozen=True)
class UsageSample:
    occurred_at: datetime
    seconds: int


@dataclass(frozen=True)
class CoverageSample:
    starts_at: datetime
    ends_at: datetime
    available: bool


def is_known(coverage: list[CoverageSample], starts_at: datetime, ends_at: datetime) -> bool:
    """Igual que metrics: un día sin intervalos es UNKNOWN y uno con un intervalo UNAVAILABLE es PARTIAL."""
    overlapping = [c for c in coverage if c.starts_at < ends_at and c.ends_at > starts_at]
    return bool(overlapping) and all(c.available for c in overlapping)


def suggest(daily_seconds: list[int], starts_at: datetime, ends_at: datetime) -> Suggestion:
    """`daily_seconds` trae el uso de cada día observado; los días sin cobertura conocida ya se quitaron."""
    days = len(daily_seconds)
    if not days:
        return Suggestion(None, None, 0, starts_at, ends_at, METHOD, INSUFFICIENT_DATA)
    total = sum(daily_seconds)
    average = (2 * total + days) // (2 * days)  # redondeo a la unidad más cercana, sin decimales
    minutes = -(-total // (days * 60))  # hacia arriba a minutos, sobre la media exacta
    # Debe poder confirmarse tal cual como base_minutes (1..1440).
    suggested = min(max(minutes, 1), MAX_BASE_MINUTES)
    return Suggestion(suggested, average, days, starts_at, ends_at, METHOD, None)
