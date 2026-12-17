import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.modules.daily_limit.application.daily_limit_service import DailyLimitService, utc_now
from app.modules.daily_limit.application.daily_quota import DailyQuota
from app.modules.daily_limit.domain.balance import DailyBalance
from app.modules.daily_limit.domain.progress import DailyProgress
from app.modules.rules.domain.entities import Rule
from app.modules.rules.domain.repositories import RuleRepository
from app.shared.logical_day import Day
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
        quota: DailyQuota,
        progress: DailyProgress,
        rules: RuleRepository,
        now: Callable[[], datetime] = utc_now,
    ):
        self._daily_limits = daily_limits
        self._quota = quota
        self._progress = progress
        self._rules = rules
        self._now = now

    def get(self, user_id: uuid.UUID) -> RulesState:
        # Si una pendiente ya debía regir, la aplica y la guarda, como GET /me/daily-limit.
        self._daily_limits.get(user_id)
        return self.read(user_id, self._now())

    def read(self, user_id: uuid.UUID, now: datetime) -> RulesState:
        """El estado en `now` sin escribir nada; una pendiente vencida se cuenta como vigente."""
        quota = self._quota.today(user_id, now)
        return RulesState(
            day=quota.day,
            balance=quota.balance,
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
