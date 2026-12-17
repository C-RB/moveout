import uuid
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.interventions.domain.entities import Reward, RewardDecision
from app.modules.interventions.infrastructure.repository import DECISIONES, decision_desde_fila


class RepositorioSqlRecompensas:
    def __init__(self, sesion: Session):
        self._sesion = sesion

    def decision_de_pausa(self, pausa_id: uuid.UUID) -> RewardDecision | None:
        fila = self._sesion.execute(text(DECISIONES + " WHERE d.pausa_id = :pausa"), {"pausa": pausa_id}).mappings().first()
        return None if fila is None else decision_desde_fila(fila)

    def conceder(
        self, usuario_id: uuid.UUID, pausa_id: uuid.UUID, operacion_id: uuid.UUID, dia_logico: date, minutos: int
    ) -> Reward:
        fila = self._sesion.execute(
            text(
                """INSERT INTO recompensa (recompensa_id, usuario_id, operacion_id, pausa_id, dia_logico, minutos)
                   VALUES (:id, :usuario, :operacion, :pausa, :dia, :minutos)
                   RETURNING recompensa_id, origen_recompensa, dia_logico, minutos, fecha_otorgamiento"""
            ),
            {
                "id": uuid.uuid4(),
                "usuario": usuario_id,
                "operacion": operacion_id,
                "pausa": pausa_id,
                "dia": dia_logico,
                "minutos": minutos,
            },
        ).mappings().one()
        return Reward(
            id=fila["recompensa_id"],
            source=fila["origen_recompensa"],
            source_id=pausa_id,
            logical_day=fila["dia_logico"],
            minutes=fila["minutos"],
            granted_at=fila["fecha_otorgamiento"],
        )

    def registrar_decision(
        self,
        usuario_id: uuid.UUID,
        intervencion_id: uuid.UUID | None,
        pausa_id: uuid.UUID,
        decision: RewardDecision,
    ) -> None:
        self._sesion.execute(
            text(
                """INSERT INTO decision_recompensa (decision_recompensa_id, usuario_id, intervencion_id,
                       pausa_id, motivo, recompensa_id)
                   VALUES (:id, :usuario, :intervencion, :pausa, :motivo, :recompensa)"""
            ),
            {
                "id": uuid.uuid4(),
                "usuario": usuario_id,
                "intervencion": intervencion_id,
                "pausa": pausa_id,
                "motivo": decision.reason,
                "recompensa": decision.reward.id if decision.reward else None,
            },
        )

    def completar_intervencion(self, intervencion_id: uuid.UUID) -> None:
        self._sesion.execute(
            text(
                """UPDATE intervencion SET estado_intervencion = 'PAUSE_COMPLETED'
                    WHERE intervencion_id = :id AND estado_intervencion = 'PAUSE_ACCEPTED'"""
            ),
            {"id": intervencion_id},
        )
