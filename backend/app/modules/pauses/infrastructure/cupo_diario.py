import uuid
from datetime import datetime

from app.modules.daily_limit.application.daily_quota import DailyQuota
from app.modules.daily_limit.domain.repositories import DailyLimitRepository
from app.modules.daily_limit.domain.rules import effective_values
from app.modules.pauses.domain.resultados import CupoHoy


class CupoDiarioCompartido:
    """El cupo de ruleta y pausas calificables, tal como lo calcula el módulo del límite diario."""

    def __init__(self, cupo: DailyQuota, limites: DailyLimitRepository):
        self._cupo = cupo
        self._limites = limites

    def hoy(self, usuario_id: uuid.UUID, instante: datetime) -> CupoHoy:
        cupo = self._cupo.today(usuario_id, instante)
        limite = effective_values(self._limites.get(usuario_id), instante)
        return CupoHoy(
            dia_logico=cupo.day.logical_day,
            habilitado=limite.extensions_enabled,
            concesiones_restantes=cupo.balance.extensions_left,
        )
