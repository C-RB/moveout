import hashlib
import uuid
from datetime import datetime

from sqlalchemy import func, insert, select, text, update
from sqlalchemy.orm import Session

from app.modules.roulette.domain.draw import Draw
from app.modules.roulette.domain.entities import Spin
from app.modules.roulette.domain.repositories import PreviousSpin
from app.modules.roulette.infrastructure.models import SpinRow
from app.shared.database import bloquear_usuario


SPIN_OPERATION = "ROULETTE_SPIN"
ACCEPT_OPERATION = "ROULETTE_ACCEPT"


def _huella(target_id: uuid.UUID, occurred_at: datetime) -> bytes:
    """Identifica la petición: a qué intervención (giro) o giro (aceptación) apunta y cuándo ocurrió."""
    return hashlib.sha256(f"{target_id}|{occurred_at.isoformat()}".encode()).digest()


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

    def find_previous(
        self, user_id: uuid.UUID, event_id: uuid.UUID, intervention_id: uuid.UUID, occurred_at: datetime
    ) -> PreviousSpin | None:
        return self._find_operation(user_id, event_id, SPIN_OPERATION, _huella(intervention_id, occurred_at))

    def find_previous_acceptance(
        self, user_id: uuid.UUID, event_id: uuid.UUID, spin_id: uuid.UUID, occurred_at: datetime
    ) -> PreviousSpin | None:
        return self._find_operation(user_id, event_id, ACCEPT_OPERATION, _huella(spin_id, occurred_at))

    def record_acceptance(
        self, user_id: uuid.UUID, event_id: uuid.UUID, spin_id: uuid.UUID, occurred_at: datetime, received_at: datetime
    ) -> None:
        self._record_operation(
            user_id, event_id, ACCEPT_OPERATION, spin_id, _huella(spin_id, occurred_at), received_at
        )

    def _find_operation(
        self, user_id: uuid.UUID, event_id: uuid.UUID, operation_type: str, huella: bytes
    ) -> PreviousSpin | None:
        row = self._session.execute(
            text(
                """SELECT tipo_operacion, recurso_id, huella, fecha_creacion FROM operacion_idempotente
                    WHERE usuario_id = :usuario AND operacion_id = :operacion"""
            ),
            {"usuario": user_id, "operacion": event_id},
        ).mappings().first()
        if row is None:
            return None
        # El mismo event_id usado para otra operación (u otra petición) es un conflicto, no un reintento.
        same_request = row["tipo_operacion"] == operation_type and bytes(row["huella"]) == huella
        return PreviousSpin(row["recurso_id"], row["fecha_creacion"], same_request)

    def _record_operation(
        self,
        user_id: uuid.UUID,
        event_id: uuid.UUID,
        operation_type: str,
        spin_id: uuid.UUID,
        huella: bytes,
        received_at: datetime,
    ) -> None:
        # received_at del ack repetido debe ser el de la petición original.
        self._session.execute(
            text(
                """INSERT INTO operacion_idempotente
                       (usuario_id, operacion_id, tipo_operacion, recurso_id, huella, fecha_creacion)
                   VALUES (:usuario, :operacion, :tipo, :giro, :huella, :recibido)"""
            ),
            {
                "usuario": user_id,
                "operacion": event_id,
                "tipo": operation_type,
                "giro": spin_id,
                "huella": huella,
                "recibido": received_at,
            },
        )

    def get(self, spin_id: uuid.UUID) -> Spin:
        return _to_entity(self._session.get(SpinRow, spin_id, populate_existing=True))

    def add(self, spin: Spin, user_id: uuid.UUID, event_id: uuid.UUID) -> None:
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
        self._record_operation(
            user_id,
            event_id,
            SPIN_OPERATION,
            spin.id,
            _huella(spin.intervention_id, spin.occurred_at),
            spin.validated_at,
        )

    def find_owned(self, user_id: uuid.UUID, spin_id: uuid.UUID) -> Spin | None:
        row = self._session.scalars(
            select(SpinRow)
            .where(
                SpinRow.giro_ruleta_id == spin_id,
                SpinRow.intervencion_id.in_(
                    text("SELECT intervencion_id FROM intervencion WHERE usuario_id = :usuario")
                ),
            )
            .params(usuario=user_id)
            .execution_options(populate_existing=True)
        ).first()
        return _to_entity(row) if row else None

    def latest_id(self, intervention_id: uuid.UUID) -> uuid.UUID:
        return self._session.scalar(
            select(SpinRow.giro_ruleta_id)
            .where(SpinRow.intervencion_id == intervention_id)
            .order_by(SpinRow.numero_giro.desc())
            .limit(1)
        )

    def mark_accepted(self, spin_id: uuid.UUID) -> None:
        self._session.execute(update(SpinRow).where(SpinRow.giro_ruleta_id == spin_id).values(aceptado=True))
