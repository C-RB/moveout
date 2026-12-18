import uuid
from typing import Protocol

from app.modules.gamification.domain.entities import Trophy


class TrophyRepository(Protocol):
    def find(
        self, user_id: uuid.UUID, unlocked: bool | None, after_id: uuid.UUID | None, limit: int
    ) -> list[Trophy]: ...

import uuid as _uuid
from datetime import date as _date, datetime as _datetime

from app.modules.accounts.domain.entities import PendingTimeZone, UserConfiguration
from app.modules.daily_limit.domain.entities import DailyLimit
from app.modules.gamification.domain.challenges import ChallengeDefinition
from app.modules.gamification.domain.entities import (
    DesafioSemanalRegistrado,
    IntervencionRegistrada,
    PausaCompletadaRegistrada,
)
from app.modules.usage.domain.entities import CoverageEvent, EventoUso


class ChallengeRepository(Protocol):
    def bloquear_usuario(self, user_id: _uuid.UUID) -> None: ...

    def configuracion(
        self, user_id: _uuid.UUID,
    ) -> tuple[UserConfiguration | None, PendingTimeZone | None, DailyLimit | None]: ...

    def definiciones(self) -> list[ChallengeDefinition]: ...

    def buscar_asignacion(
        self, user_id: _uuid.UUID, week_start: _date,
    ) -> DesafioSemanalRegistrado | None: ...

    def buscar_asignacion_por_id(
        self, user_id: _uuid.UUID, assignment_id: _uuid.UUID,
    ) -> DesafioSemanalRegistrado | None: ...

    def codigo_semana_anterior(
        self, user_id: _uuid.UUID, week_start: _date,
    ) -> str | None: ...

    def listar_historial(
        self, user_id: _uuid.UUID, hasta_semana: _date, antes_de_semana: _date | None, limit: int,
    ) -> list[DesafioSemanalRegistrado]: ...

    def crear_asignacion(
        self, user_id: _uuid.UUID, week_start: _date, code: str,
    ) -> DesafioSemanalRegistrado: ...

    def actualizar_progreso(
        self, assignment_id: _uuid.UUID, current: int, completed: bool,
        completed_at: _datetime | None,
    ) -> None: ...

    def pausas_completadas(
        self, user_id: _uuid.UUID, desde: _datetime, hasta: _datetime,
    ) -> list[PausaCompletadaRegistrada]: ...

    def intervenciones(
        self, user_id: _uuid.UUID, desde: _datetime, hasta: _datetime,
    ) -> list[IntervencionRegistrada]: ...

    def sesiones(
        self, user_id: _uuid.UUID, desde: _datetime, hasta: _datetime,
    ) -> list[EventoUso]: ...

    def coberturas(
        self, user_id: _uuid.UUID, desde: _datetime, hasta: _datetime,
    ) -> list[CoverageEvent]: ...

    def recompensas(
        self, user_id: _uuid.UUID, week_start: _date, week_end: _date,
    ) -> dict[_date, list[int]]: ...
