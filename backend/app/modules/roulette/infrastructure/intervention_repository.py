import uuid
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.roulette.domain.entities import Intervention, Reward, RewardDecision


def _decision(row) -> RewardDecision:
    reward = None
    if row["recompensa_id"] is not None:
        reward = Reward(
            id=row["recompensa_id"],
            source=row["origen_recompensa"],
            source_id=row["pausa_id"] or row["giro_ruleta_id"],
            logical_day=row["dia_logico"],
            minutes=row["minutos"],
            granted_at=row["fecha_otorgamiento"],
        )
    return RewardDecision(reason=row["motivo"], reward=reward)


class SqlInterventionRepository:
    """Lee y actualiza la intervención para la ruleta. La API de intervenciones (#29–#31) es de Andrés."""

    def __init__(self, session: Session):
        self._session = session

    def get(self, intervention_id: uuid.UUID) -> Intervention:
        parametros = {"intervencion": intervention_id}
        row = self._session.execute(
            text(
                """SELECT i.*, e.paquete_app FROM intervencion i
                     JOIN evento_uso e ON e.evento_uso_id = i.evento_uso_id
                    WHERE i.intervencion_id = :intervencion"""
            ),
            parametros,
        ).mappings().one()
        rule_ids = self._session.scalars(
            text(
                """SELECT regla_id FROM intervencion_regla
                    WHERE intervencion_id = :intervencion ORDER BY regla_id"""
            ),
            parametros,
        ).all()
        decisions = self._session.execute(
            text(
                """SELECT d.motivo, d.giro_ruleta_id, d.pausa_id, d.recompensa_id,
                          r.origen_recompensa, r.dia_logico, r.minutos, r.fecha_otorgamiento
                     FROM decision_recompensa d
                     LEFT JOIN recompensa r ON r.recompensa_id = d.recompensa_id
                    WHERE d.intervencion_id = :intervencion
                    ORDER BY d.fecha_decision, d.decision_recompensa_id"""
            ),
            parametros,
        ).mappings()
        return Intervention(
            id=row["intervencion_id"],
            usage_event_id=row["evento_uso_id"],
            app_package=row["paquete_app"],
            matched_rule_ids=list(rule_ids),
            daily_limit_triggered=row["por_limite_diario"],
            requested_level=row["nivel_solicitado"],
            applied_level=row["nivel_aplicado"],
            state=row["estado_intervencion"],
            postponements=row["aplazamientos"],
            resume_at=row["reanudar_en"],
            limited_until=row["limitada_hasta"],
            created_at=row["fecha_creacion"],
            reward_decisions=[_decision(decision) for decision in decisions],
        )

    def set_state(self, intervention_id: uuid.UUID, state: str) -> None:
        self._session.execute(
            text("UPDATE intervencion SET estado_intervencion = :estado WHERE intervencion_id = :intervencion"),
            {"estado": state, "intervencion": intervention_id},
        )

    def decision_for(self, spin_id: uuid.UUID) -> RewardDecision:
        row = self._session.execute(
            text(
                """SELECT d.motivo, d.giro_ruleta_id, d.pausa_id, d.recompensa_id,
                          r.origen_recompensa, r.dia_logico, r.minutos, r.fecha_otorgamiento
                     FROM decision_recompensa d
                     LEFT JOIN recompensa r ON r.recompensa_id = d.recompensa_id
                    WHERE d.giro_ruleta_id = :giro"""
            ),
            {"giro": spin_id},
        ).mappings().one()
        return _decision(row)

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
