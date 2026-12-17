import uuid

from sqlalchemy import delete, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.orm import Session

from app.modules.exercises.domain.entities import Preference, PreferenceValues
from app.modules.exercises.infrastructure.models import PreferenceRow, preference_context


def _columns(values: PreferenceValues) -> dict:
    return {
        "series": values.sets,
        "segundos_activos": values.active_seconds,
        "segundos_descanso": values.rest_seconds,
        "excluido": values.excluded,
    }


class SqlPreferenceRepository:
    def __init__(self, session: Session):
        self._session = session

    def get(self, user_id: uuid.UUID, exercise_id: uuid.UUID) -> Preference | None:
        row = self._session.get(PreferenceRow, (user_id, exercise_id), populate_existing=True)
        if row is None:
            return None
        context_ids = self._session.scalars(
            select(preference_context.c.contexto_id)
            .where(
                preference_context.c.usuario_id == user_id,
                preference_context.c.ejercicio_id == exercise_id,
            )
            .order_by(preference_context.c.contexto_id)
        )
        values = PreferenceValues(
            sets=row.series,
            active_seconds=row.segundos_activos,
            rest_seconds=row.segundos_descanso,
            allowed_context_ids=list(context_ids),
            excluded=row.excluido,
        )
        return Preference(exercise_id, values, row.version_registro, row.fecha_actualizacion)

    def find(self, user_id: uuid.UUID) -> list[Preference]:
        rows = self._session.scalars(
            select(PreferenceRow)
            .where(PreferenceRow.usuario_id == user_id)
            .order_by(PreferenceRow.ejercicio_id)
            .execution_options(populate_existing=True)
        ).all()
        contexts: dict[uuid.UUID, list[uuid.UUID]] = {}
        for exercise_id, context_id in self._session.execute(
            select(preference_context.c.ejercicio_id, preference_context.c.contexto_id)
            .where(preference_context.c.usuario_id == user_id)
            .order_by(preference_context.c.contexto_id)
        ):
            contexts.setdefault(exercise_id, []).append(context_id)
        return [
            Preference(
                row.ejercicio_id,
                PreferenceValues(
                    sets=row.series,
                    active_seconds=row.segundos_activos,
                    rest_seconds=row.segundos_descanso,
                    allowed_context_ids=contexts.get(row.ejercicio_id, []),
                    excluded=row.excluido,
                ),
                row.version_registro,
                row.fecha_actualizacion,
            )
            for row in rows
        ]

    def create(self, user_id: uuid.UUID, exercise_id: uuid.UUID, values: PreferenceValues) -> bool:
        statement = (
            postgresql_insert(PreferenceRow)
            .values(usuario_id=user_id, ejercicio_id=exercise_id, **_columns(values))
            .on_conflict_do_nothing()
            .returning(PreferenceRow.usuario_id)
        )
        # `rowcount` no es confiable aquí: sin fila devuelta, ya existía.
        if self._session.execute(statement).first() is None:
            return False
        self._write_contexts(user_id, exercise_id, values.allowed_context_ids)
        return True

    def replace(
        self,
        user_id: uuid.UUID,
        exercise_id: uuid.UUID,
        values: PreferenceValues,
        expected_version: int,
    ) -> bool:
        # Filtrar por versión hace atómico el If-Match.
        statement = (
            update(PreferenceRow)
            .where(
                PreferenceRow.usuario_id == user_id,
                PreferenceRow.ejercicio_id == exercise_id,
                PreferenceRow.version_registro == expected_version,
            )
            .values(**_columns(values))
        )
        if self._session.execute(statement).rowcount == 0:
            return False
        self._session.execute(
            delete(preference_context).where(
                preference_context.c.usuario_id == user_id,
                preference_context.c.ejercicio_id == exercise_id,
            )
        )
        self._write_contexts(user_id, exercise_id, values.allowed_context_ids)
        return True

    def _write_contexts(
        self, user_id: uuid.UUID, exercise_id: uuid.UUID, context_ids: list[uuid.UUID]
    ) -> None:
        rows = [
            {"usuario_id": user_id, "ejercicio_id": exercise_id, "contexto_id": context_id}
            for context_id in set(context_ids)
        ]
        if rows:
            self._session.execute(insert(preference_context), rows)

    def incrementar_configuracion(self, user_id: uuid.UUID) -> None:
        self._session.execute(text("SELECT incrementar_configuracion(:usuario)"), {"usuario": user_id})
