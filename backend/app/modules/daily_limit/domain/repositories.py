import uuid
from datetime import datetime
from typing import Protocol

from app.modules.daily_limit.domain.entities import DailyLimit


class DailyLimitRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def incrementar_configuracion(self, user_id: uuid.UUID) -> None: ...

    def get(self, user_id: uuid.UUID) -> DailyLimit | None:
        """El límite guardado con su pendiente, o None si nunca se guardó."""

    def apply_pending(self, user_id: uuid.UUID, now: datetime) -> bool:
        """Pasa a vigente la pendiente cuyo vigente_desde ya llegó. False si no había ninguna."""
