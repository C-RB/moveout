import uuid

from sqlalchemy import func, insert, select, text, update
from sqlalchemy.orm import Session

from app.modules.roulette.domain.draw import Draw
from app.modules.roulette.domain.entities import Spin
from app.modules.roulette.infrastructure.models import SpinRow
from app.shared.database import bloquear_usuario


def _to_entity(row: SpinRow) -> Spin:
    draw = Draw(
        index=row.numero_giro,
        multiplier=row.multiplicador,
        outcome=row.tipo_resultado,
        pause_type=row.tipo_pausa,
        minutes=row.minutos_premio,
    )
    return Spin(
        id=row.giro_ruleta_id,
        intervention_id=row.intervencion_id,
        draw=draw,
        occurred_at=row.fecha_ocurrencia,
        validated_at=row.fecha_validacion,
        accepted=row.aceptado,
        discarded=row.descartado,
    )


class SqlSpinRepository:
    def __init__(self, session: Session):
        self._session = session

    def lock_user(self, user_id: uuid.UUID) -> None:
        bloquear_usuario(self._session, user_id)

    def intervention_state(self, user_id: uuid.UUID, intervention_id: uuid.UUID) -> str | None:
        return self._session.scalar(
            text(
                """SELECT estado_intervencion FROM intervencion
                    WHERE intervencion_id = :intervencion AND usuario_id = :usuario"""
            ),
            {"intervencion": intervention_id, "usuario": user_id},
        )

    def count(self, intervention_id: uuid.UUID) -> int:
        return self._session.scalar(
            select(func.count()).select_from(SpinRow).where(SpinRow.intervencion_id == intervention_id)
        )

    def discard_pending(self, intervention_id: uuid.UUID) -> None:
        self._session.execute(
            update(SpinRow)
            .where(
                SpinRow.intervencion_id == intervention_id,
                SpinRow.aceptado.is_(False),
                SpinRow.descartado.is_(False),
            )
            .values(descartado=True)
        )

    def add(self, spin: Spin) -> None:
        draw = spin.draw
        self._session.execute(
            insert(SpinRow).values(
                giro_ruleta_id=spin.id,
                intervencion_id=spin.intervention_id,
                numero_giro=draw.index,
                multiplicador=draw.multiplier,
                tipo_resultado=draw.outcome,
                tipo_pausa=draw.pause_type,
                minutos_premio=draw.minutes,
                fecha_ocurrencia=spin.occurred_at,
                fecha_validacion=spin.validated_at,
                aceptado=spin.accepted,
                descartado=spin.discarded,
            )
        )
