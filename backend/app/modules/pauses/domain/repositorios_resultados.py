import uuid
from datetime import date, datetime
from typing import Protocol

from app.modules.interventions.domain.entities import Reward, RewardDecision
from app.modules.pauses.domain.resultados import CupoHoy, ResultadoGuardado, ResultadoPausa


class RepositorioResultados(Protocol):
    def obtener(self, event_id: uuid.UUID) -> ResultadoGuardado | None:
        """El resultado con ese `event_id`, sea de quien sea."""

    def agregar(self, resultado: ResultadoPausa) -> datetime | None:
        """Fecha de recepción, o None si el `event_id` ya estaba registrado."""

    def desenlaces_recientes(self, usuario_id: uuid.UUID, ejercicio_id: uuid.UUID, limite: int) -> list[str]:
        """Desenlaces finales del ejercicio, del más reciente al más antiguo."""


class RepositorioRecompensas(Protocol):
    def decision_de_pausa(self, pausa_id: uuid.UUID) -> RewardDecision | None: ...

    def conceder(
        self, usuario_id: uuid.UUID, pausa_id: uuid.UUID, operacion_id: uuid.UUID, dia_logico: date, minutos: int
    ) -> Reward: ...

    def registrar_decision(
        self,
        usuario_id: uuid.UUID,
        intervencion_id: uuid.UUID | None,
        pausa_id: uuid.UUID,
        decision: RewardDecision,
    ) -> None: ...

    def completar_intervencion(self, intervencion_id: uuid.UUID) -> None:
        """PAUSE_ACCEPTED pasa a PAUSE_COMPLETED; en otro estado no cambia nada."""


class CupoDiario(Protocol):
    def hoy(self, usuario_id: uuid.UUID, instante: datetime) -> CupoHoy:
        """El cupo del día lógico que contiene `instante`, no el de ahora."""
