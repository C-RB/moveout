import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.modules.daily_limit.application.daily_limit_service import DailyLimitService, utc_now
from app.modules.daily_limit.domain.balance import DailyBalance, calculate_balance
from app.modules.daily_limit.domain.progress import DailyProgress
from app.modules.daily_limit.domain.repositories import DailyLimitRepository
from app.modules.daily_limit.domain.usage_history import UsageHistory
from app.modules.rules.domain.entities import Rule
from app.modules.rules.domain.repositories import RuleRepository
from app.shared.logical_day import Day, calcular_dia_logico
from app.shared.pagination import MAX_LIMIT


@dataclass(frozen=True)
class RulesState:
    day: Day
    balance: DailyBalance
    compliant_days: int
    rules: list[Rule]


class RulesStateService:
    def __init__(
        self,
        daily_limits: DailyLimitService,
        limits: DailyLimitRepository,
        history: UsageHistory,
        progress: DailyProgress,
        rules: RuleRepository,
        now: Callable[[], datetime] = utc_now,
    ):
        self._daily_limits = daily_limits
        self._limits = limits
        self._history = history
        self._progress = progress
        self._rules = rules
        self._now = now

    def get(self, user_id: uuid.UUID) -> RulesState:
        # Primero el límite: si una pendiente ya debía regir, se aplica y cambia la hora de reinicio.
        limit = self._daily_limits.get(user_id).values
        day = calcular_dia_logico(self._now(), self._limits.time_zone(user_id), limit.reset_time)

        usage = self._history.usage(user_id, limit.app_packages, day.starts_at, day.ends_at)
        balance = calculate_balance(
            limit,
            self._progress.reward_minutes(user_id, day.logical_day),
            sum(sample.seconds for sample in usage),
        )
        return RulesState(
            day=day,
            balance=balance,
            compliant_days=self._progress.current_streak(user_id),
            rules=self._enabled_rules(user_id),
        )

    def _enabled_rules(self, user_id: uuid.UUID) -> list[Rule]:
        rules, after = [], None
        while True:
            page = self._rules.find(user_id, True, after, MAX_LIMIT)
            rules += page
            if len(page) < MAX_LIMIT:
                return rules
            after = (page[-1].values.type, page[-1].id)
