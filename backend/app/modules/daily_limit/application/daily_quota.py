import uuid
from dataclasses import dataclass
from datetime import datetime

from app.modules.daily_limit.domain.balance import DailyBalance, calculate_balance
from app.modules.daily_limit.domain.progress import DailyProgress
from app.modules.daily_limit.domain.repositories import DailyLimitRepository
from app.modules.daily_limit.domain.rules import effective_values
from app.modules.daily_limit.domain.usage_history import UsageHistory
from app.shared.logical_day import Day, calcular_dia_logico


@dataclass(frozen=True)
class Quota:
    day: Day
    balance: DailyBalance


class DailyQuota:
    """Cupo diario compartido del día lógico en curso (#13, #40, pausas calificables).

    Solo lee: se puede usar dentro de una transacción que tiene bloqueada a la persona.
    """

    def __init__(self, limits: DailyLimitRepository, history: UsageHistory, progress: DailyProgress):
        self._limits = limits
        self._history = history
        self._progress = progress

    def today(self, user_id: uuid.UUID, now: datetime) -> Quota:
        limit = effective_values(self._limits.get(user_id), now)
        day = calcular_dia_logico(now, self._limits.time_zone(user_id, now), limit.reset_time)
        usage = self._history.usage(user_id, limit.app_packages, day.starts_at, day.ends_at)
        balance = calculate_balance(
            limit,
            self._progress.reward_minutes(user_id, day.logical_day),
            sum(sample.seconds for sample in usage),
        )
        return Quota(day=day, balance=balance)
