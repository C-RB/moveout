import uuid
from datetime import datetime
from typing import Protocol

from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues, PendingLimit


class DailyLimitRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def incrementar_configuracion(self, user_id: uuid.UUID) -> None: ...

    def get(self, user_id: uuid.UUID) -> DailyLimit | None:
        """El límite guardado con su pendiente, o None si nunca se guardó."""

    def apply_pending(self, user_id: uuid.UUID, now: datetime) -> bool:
        """Pasa a vigente la pendiente cuyo vigente_desde ya llegó. False si no había ninguna."""

    def time_zone(self, user_id: uuid.UUID, at: datetime) -> str:
        """Zona horaria que rige en `at`, o la por defecto si aún no tiene configuración.

        Incluye el cambio de zona pendiente cuyo vigente_desde ya llegó aunque nadie lo haya aplicado.
        """

    def create(self, user_id: uuid.UUID, values: DailyLimitValues) -> None:
        """Primer guardado: queda vigente de inmediato, con versión 1."""

    def schedule(self, user_id: uuid.UUID, pending: PendingLimit | None, expected_version: int) -> bool:
        """Reemplaza la pendiente (None la cancela) y sube la versión. False si la versión cambió."""
