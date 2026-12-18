import uuid
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.interventions.infrastructure.repository import (
    DECISIONES, ConsultasIntervenciones, decision_desde_fila,
)
from app.shared.errors import ApiError
from app.modules.interventions.domain.entities import Intervention, Reward, RewardDecision


class SqlInterventionRepository:
    """Persiste las decisiones y los cambios de estado de la ruleta."""

    def __init__(self, session: Session):
        self._session = session
        self._consultas = ConsultasIntervenciones(session)

    def get(self, user_id: uuid.UUID, intervention_id: uuid.UUID) -> Intervention:
        intervention = self._consultas.obtener(user_id, intervention_id)
        if intervention is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        return intervention

    def set_state(self, intervention_id: uuid.UUID, state: str) -> None:
        self._session.execute(
            text("""
                UPDATE intervencion
                   SET estado_intervencion = :estado,
                       reanudar_en = CASE
                           WHEN estado_intervencion = 'POSTPONED' AND CAST(:estado AS varchar) <> 'POSTPONED' THEN NULL
                           ELSE reanudar_en
                       END
                 WHERE intervencion_id = :intervencion
            """),
            {"estado": state, "intervencion": intervention_id},
        )

    def decision_for(self, spin_id: uuid.UUID) -> RewardDecision:
        row = self._session.execute(
            text(
                DECISIONES + " WHERE d.giro_ruleta_id = :giro"
            ),
            {"giro": spin_id},
        ).mappings().one()
        return decision_desde_fila(row)

    def has_decision(self, spin_id: uuid.UUID) -> bool:
        return self._session.scalar(
            text("SELECT EXISTS (SELECT 1 FROM decision_recompensa WHERE giro_ruleta_id = :giro)"),
            {"giro": spin_id},
        )

    def add_reward(
        self, user_id: uuid.UUID, spin_id: uuid.UUID, operation_id: uuid.UUID, logical_day: date, minutes: int
    ) -> Reward:
        row = self._session.execute(
            text(
                """INSERT INTO recompensa (recompensa_id, usuario_id, operacion_id, giro_ruleta_id,
                       dia_logico, minutos)
                   VALUES (:id, :usuario, :operacion, :giro, :dia, :minutos)
                   RETURNING recompensa_id, origen_recompensa, dia_logico, minutos, fecha_otorgamiento"""
            ),
            {
                "id": uuid.uuid4(),
                "usuario": user_id,
                "operacion": operation_id,
                "giro": spin_id,
                "dia": logical_day,
                "minutos": minutes,
            },
        ).mappings().one()
        return Reward(
            id=row["recompensa_id"],
            source=row["origen_recompensa"],
            source_id=spin_id,
            logical_day=row["dia_logico"],
            minutes=row["minutos"],
            granted_at=row["fecha_otorgamiento"],
        )

    def add_decision(
        self, user_id: uuid.UUID, intervention_id: uuid.UUID, spin_id: uuid.UUID, decision: RewardDecision
    ) -> None:
        self._session.execute(
            text(
                """INSERT INTO decision_recompensa (decision_recompensa_id, usuario_id, intervencion_id,
                       giro_ruleta_id, motivo, recompensa_id)
                   VALUES (:id, :usuario, :intervencion, :giro, :motivo, :recompensa)"""
            ),
            {
                "id": uuid.uuid4(),
                "usuario": user_id,
                "intervencion": intervention_id,
                "giro": spin_id,
                "motivo": decision.reason,
                "recompensa": decision.reward.id if decision.reward else None,
            },
        )
