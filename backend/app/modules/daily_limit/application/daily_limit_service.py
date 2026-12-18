import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues, PendingLimit
from app.modules.daily_limit.domain.repositories import DailyLimitRepository
from app.modules.daily_limit.domain.rules import default_daily_limit, find_limit_problems
from app.shared.errors import ApiError
from app.shared.logical_day import calcular_dia_logico


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DailyLimitService:
    def __init__(
        self,
        limits: DailyLimitRepository,
        commit: Callable[[], None],
        now: Callable[[], datetime] | None = None,
    ):
        self._limits = limits
        self._commit = commit
        self._now = now or utc_now

    def get(
        self, user_id: uuid.UUID, now: datetime | None = None, *, commit: bool = True
    ) -> DailyLimit:
        now = self._now() if now is None else now
        limit = self.read(user_id)
        if limit.pending is not None and limit.pending.effective_from <= now:
            limit = self._apply_due_pending(user_id, now, commit=commit)
        return limit

    def read(self, user_id: uuid.UUID) -> DailyLimit:
        """El límite tal como está guardado, sin aplicar pendientes: no escribe ni commitea."""
        return self._limits.get(user_id) or default_daily_limit()

    def update(self, user_id: uuid.UUID, values: DailyLimitValues, expected_version: int) -> DailyLimit:
        self._limits.lock_user(user_id)
        limit = self._limits.get(user_id)

        # El primer guardado (If-Match "0") rige de inmediato: no hay un límite anterior que respetar.
        if limit is None:
            if expected_version != 0:
                raise ApiError(412, "VERSION_CONFLICT")
            self._require_valid(values)
            self._limits.create(user_id, values)
            return self._save(user_id)

        # Una pendiente vencida ya es la configuración vigente; aplicarla cambia la versión.
        applied = self._limits.apply_pending(user_id, self._now())
        if applied:
            limit = self._limits.get(user_id)
        if limit.version != expected_version:
            raise ApiError(412, "VERSION_CONFLICT")
        self._require_valid(values)

        pending = self._next_pending(user_id, limit, values)
        if pending == limit.pending:
            # Nada nuevo que programar; solo se guarda la pendiente que se acaba de aplicar, si la hubo.
            return self._save(user_id) if applied else limit
        if not self._limits.schedule(user_id, pending, expected_version):
            raise ApiError(412, "VERSION_CONFLICT")
        return self._save(user_id)

    def _next_pending(
        self, user_id: uuid.UUID, limit: DailyLimit, values: DailyLimitValues
    ) -> PendingLimit | None:
        """D07: los cambios rigen desde el siguiente día lógico. Volver a lo vigente cancela la pendiente."""
        if values == limit.values:
            return None
        if limit.pending is not None and limit.pending.values == values:
            return limit.pending
        now = self._now()
        day = calcular_dia_logico(now, self._limits.time_zone(user_id, now), limit.values.reset_time)
        return PendingLimit(values=values, effective_from=day.ends_at)

    def _apply_due_pending(self, user_id: uuid.UUID, now: datetime, *, commit: bool = True) -> DailyLimit:
        # Bajo el bloqueo, por si otra petición ya la aplicó mientras tanto.
        self._limits.lock_user(user_id)
        if self._limits.apply_pending(user_id, now):
            return self._save(user_id, commit=commit)
        return self._limits.get(user_id)

    def _save(self, user_id: uuid.UUID, *, commit: bool = True) -> DailyLimit:
        self._limits.incrementar_configuracion(user_id)
        if commit:
            self._commit()
        return self._limits.get(user_id)

    def _require_valid(self, values: DailyLimitValues) -> None:
        problems = find_limit_problems(values)
        if problems:
            raise ApiError(422, "VALIDATION_ERROR", problems)
