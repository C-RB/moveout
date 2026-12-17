import uuid
from datetime import datetime

from sqlalchemy import func, select, tuple_, update
from sqlalchemy.orm import Session

from app.modules.pauses.domain.entities import FrozenConfiguration, Pause
from app.modules.pauses.infrastructure.models import PauseRow
from app.shared.models import IdempotentOperationRow

OPERATION_TYPE = "PAUSE_CREATE"


def _to_entity(row: PauseRow) -> Pause:
    return Pause(
        id=row.pausa_id,
        user_id=row.usuario_id,
        local_pause_id=row.pausa_local_id,
        intervention_id=row.intervencion_id,
        origin=row.origen,
        context_id=row.contexto_id,
        exercise_id=row.ejercicio_id,
        spin_id=row.giro_ruleta_id,
        pause_type=row.tipo_pausa,
        verification_method=row.metodo_verificacion,
        config_version=row.version_configuracion,
        state=row.estado_pausa,
        started_at=row.fecha_inicio,
        configuration=FrozenConfiguration(
            sets=row.series_efectivas,
            repetitions=row.repeticiones_efectivas,
            active_seconds=row.segundos_activos_efectivos,
            rest_seconds=row.segundos_descanso_efectivos,
            estimated_duration_seconds=row.duracion_estimada_segundos,
        ),
    )


def _to_row(pause: Pause) -> PauseRow:
    return PauseRow(
        pausa_id=pause.id,
        usuario_id=pause.user_id,
        pausa_local_id=pause.local_pause_id,
        ejercicio_id=pause.exercise_id,
        intervencion_id=pause.intervention_id,
        giro_ruleta_id=pause.spin_id,
        contexto_id=pause.context_id,
        origen=pause.origin,
        tipo_pausa=pause.pause_type,
        metodo_verificacion=pause.verification_method,
        version_configuracion=pause.config_version,
        estado_pausa=pause.state,
        fecha_inicio=pause.started_at,
        series_efectivas=pause.configuration.sets,
        repeticiones_efectivas=pause.configuration.repetitions,
        segundos_activos_efectivos=pause.configuration.active_seconds,
        segundos_descanso_efectivos=pause.configuration.rest_seconds,
        duracion_estimada_segundos=pause.configuration.estimated_duration_seconds,
    )


class SqlPauseRepository:
    def __init__(self, session: Session):
        self._session = session

    def lock_user(self, user_id: uuid.UUID) -> None:
        self._session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(user_id), 0))))

    def operation_exists(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> bool:
        return self._session.get(IdempotentOperationRow, (user_id, operation_id)) is not None

    def get_by_operation(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> Pause | None:
        operation = self._session.get(IdempotentOperationRow, (user_id, operation_id))
        if operation is None or operation.tipo_operacion != OPERATION_TYPE:
            return None
        return self.get(user_id, operation.recurso_id)

    def get_by_local_id(self, user_id: uuid.UUID, local_pause_id: uuid.UUID) -> Pause | None:
        return self._first(PauseRow.usuario_id == user_id, PauseRow.pausa_local_id == local_pause_id)

    def get(self, user_id: uuid.UUID, pause_id: uuid.UUID) -> Pause | None:
        return self._first(PauseRow.usuario_id == user_id, PauseRow.pausa_id == pause_id)

    def find(
        self,
        user_id: uuid.UUID,
        started_from: datetime,
        started_before: datetime,
        state: str | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Pause]:
        query = select(PauseRow).where(
            PauseRow.usuario_id == user_id,
            PauseRow.fecha_inicio >= started_from,
            PauseRow.fecha_inicio < started_before,
        )
        if state is not None:
            query = query.where(PauseRow.estado_pausa == state)
        if after is not None:
            query = query.where(tuple_(PauseRow.fecha_inicio, PauseRow.pausa_id) < after)

        query = query.order_by(PauseRow.fecha_inicio.desc(), PauseRow.pausa_id.desc()).limit(limit)
        return [_to_entity(row) for row in self._session.scalars(query)]

    def add(self, pause: Pause, operation_id: uuid.UUID) -> None:
        self._session.add(_to_row(pause))
        self._session.add(
            IdempotentOperationRow(
                usuario_id=pause.user_id,
                operacion_id=operation_id,
                tipo_operacion=OPERATION_TYPE,
                recurso_id=pause.id,
            )
        )
        self._session.flush()

    def cambiar_estado(self, pause_id: uuid.UUID, state: str) -> None:
        self._session.execute(update(PauseRow).where(PauseRow.pausa_id == pause_id).values(estado_pausa=state))

    def _first(self, *conditions) -> Pause | None:
        row = self._session.scalars(select(PauseRow).where(*conditions)).first()
        return _to_entity(row) if row else None
