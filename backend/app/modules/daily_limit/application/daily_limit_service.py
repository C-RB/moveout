import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from app.modules.daily_limit.domain.entities import DailyLimit
from app.modules.daily_limit.domain.repositories import DailyLimitRepository
from app.modules.daily_limit.domain.rules import default_daily_limit


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DailyLimitService:
    def __init__(
        self,
        limits: DailyLimitRepository,
        commit: Callable[[], None],
        now: Callable[[], datetime] = utc_now,
    ):
        self._limits = limits
        self._commit = commit
        self._now = now

    def get(self, user_id: uuid.UUID) -> DailyLimit:
        limit = self._limits.get(user_id)
        if limit is None:
            return default_daily_limit()
        if limit.pending is not None and limit.pending.effective_from <= self._now():
            limit = self._apply_due_pending(user_id)
        return limit

    def _apply_due_pending(self, user_id: uuid.UUID) -> DailyLimit:
        # Bajo el bloqueo, por si otra petición ya la aplicó mientras tanto.
        self._limits.lock_user(user_id)
        if self._limits.apply_pending(user_id, self._now()):
            self._limits.incrementar_configuracion(user_id)
            self._commit()
        return self._limits.get(user_id)
