"""Cupo diario compartido (RF-07/RF-38): lo usan el estado de reglas (#13), la ruleta (#40) y las
pausas calificables. Es puro: recibe lo ya consultado del día lógico."""
from dataclasses import dataclass

from app.modules.daily_limit.domain.entities import DailyLimitValues


@dataclass(frozen=True)
class DailyBalance:
    base_minutes: int
    extra_minutes: int
    effective_minutes: int
    used_seconds: int
    remaining_seconds: int
    extension_count: int  # D08: concesiones, no minutos
    max_daily_extensions: int

    @property
    def extensions_left(self) -> int:
        """Concesiones que aún caben hoy; ruleta y pausas comparten el mismo máximo."""
        return max(0, self.max_daily_extensions - self.extension_count)


def calculate_balance(limit: DailyLimitValues, reward_minutes: list[int], used_seconds: int) -> DailyBalance:
    """`reward_minutes` trae una entrada por recompensa confirmada del día (+5 o +10)."""
    extra_minutes = sum(reward_minutes)
    effective_minutes = limit.base_minutes + extra_minutes
    return DailyBalance(
        base_minutes=limit.base_minutes,
        extra_minutes=extra_minutes,
        effective_minutes=effective_minutes,
        used_seconds=used_seconds,
        remaining_seconds=max(0, effective_minutes * 60 - used_seconds),
        extension_count=len(reward_minutes),
        max_daily_extensions=limit.max_daily_extensions,
    )
