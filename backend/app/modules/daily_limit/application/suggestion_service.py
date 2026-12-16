import uuid
from collections.abc import Callable
from datetime import datetime, time, timedelta

from app.modules.daily_limit.application.daily_limit_service import utc_now
from app.modules.daily_limit.domain.repositories import DailyLimitRepository
from app.modules.daily_limit.domain.rules import DEFAULT_VALUES
from app.modules.daily_limit.domain.suggestion import OBSERVED_DAYS, Suggestion, is_known, suggest
from app.modules.daily_limit.domain.usage_history import UsageHistory
from app.shared.logical_day import calcular_dia_logico, dia_logico_de_fecha


class SuggestionService:
    def __init__(
        self,
        limits: DailyLimitRepository,
        history: UsageHistory,
        now: Callable[[], datetime] = utc_now,
    ):
        self._limits = limits
        self._history = history
        self._now = now

    def suggest(self, user_id: uuid.UUID, app_packages: list[str]) -> Suggestion:
        now = self._now()
        zone = self._limits.time_zone(user_id)
        reset_time = self._reset_time(user_id, now)

        # Los últimos siete días lógicos completos: el día en curso queda fuera.
        today = calcular_dia_logico(now, zone, reset_time)
        days = [
            dia_logico_de_fecha(today.logical_day - timedelta(days=offset), zone, reset_time)
            for offset in range(OBSERVED_DAYS, 0, -1)
        ]
        starts_at, ends_at = days[0].starts_at, today.starts_at

        usage = self._history.usage(user_id, app_packages, starts_at, ends_at)
        coverage = self._history.coverage(user_id, app_packages, starts_at, ends_at)
        daily_seconds = [
            sum(sample.seconds for sample in usage if day.starts_at <= sample.occurred_at < day.ends_at)
            for day in days
            if is_known(coverage, day.starts_at, day.ends_at)
        ]
        return suggest(daily_seconds, starts_at, ends_at)

    def _reset_time(self, user_id: uuid.UUID, now: datetime) -> time:
        # La hora de reinicio vigente, contando una pendiente que ya debía regir. Solo lee.
        limit = self._limits.get(user_id)
        if limit is None:
            return DEFAULT_VALUES.reset_time
        if limit.pending is not None and limit.pending.effective_from <= now:
            return limit.pending.values.reset_time
        return limit.values.reset_time
