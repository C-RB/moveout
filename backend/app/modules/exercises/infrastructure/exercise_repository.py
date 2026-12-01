import uuid

from sqlalchemy import exists, select, tuple_
from sqlalchemy.orm import Session

from app.modules.exercises.domain.entities import Configuration, Exercise
from app.modules.exercises.domain.repositories import CatalogFilter
from app.modules.exercises.infrastructure.models import ExercisePauseTypeRow, ExerciseRow, PreferenceRow


def _to_entity(row: ExerciseRow) -> Exercise:
    return Exercise(
        id=row.ejercicio_id,
        name=row.nombre,
        category=row.categoria,
        pause_types=sorted(item.tipo_pausa for item in row.tipos_pausa),
        difficulty=row.dificultad,
        requires_camera=row.requiere_camara,
        configuration=Configuration(
            sets=row.series,
            repetitions=row.repeticiones,
            active_seconds=row.segundos_activos,
            rest_seconds=row.segundos_descanso,
            seconds_per_rep=row.segundos_por_repeticion,
        ),
        steps=[item.texto for item in row.pasos],
        space_required=row.espacio_requerido,
        precautions=[item.texto for item in row.precauciones],
        stop_signals=[item.texto for item in row.senales_detencion],
        alternative_exercise_id=row.ejercicio_alternativo_id,
        reference=row.referencia_fuente,
        reviewed=row.publicado,
    )


class SqlExerciseRepository:
    def __init__(self, session: Session):
        self._session = session

    def find_published(
        self, criteria: CatalogFilter, after: tuple[str, uuid.UUID] | None, limit: int
    ) -> list[Exercise]:
        excluded_by_user = exists().where(
            PreferenceRow.usuario_id == criteria.user_id,
            PreferenceRow.ejercicio_id == ExerciseRow.ejercicio_id,
            PreferenceRow.excluido,
        )
        query = select(ExerciseRow).where(
            ExerciseRow.publicado,
            excluded_by_user if criteria.only_excluded else ~excluded_by_user,
        )
        if criteria.difficulty is not None:
            query = query.where(ExerciseRow.dificultad == criteria.difficulty)
        if criteria.requires_camera is not None:
            query = query.where(ExerciseRow.requiere_camara == criteria.requires_camera)
        if criteria.categories is not None:
            query = query.where(ExerciseRow.categoria.in_(criteria.categories))
        if criteria.pause_type is not None:
            query = query.where(ExerciseRow.tipos_pausa.any(ExercisePauseTypeRow.tipo_pausa == criteria.pause_type))
        if after is not None:
            query = query.where(tuple_(ExerciseRow.nombre, ExerciseRow.ejercicio_id) > after)

        query = query.order_by(ExerciseRow.nombre, ExerciseRow.ejercicio_id).limit(limit)
        return [_to_entity(row) for row in self._session.scalars(query)]

    def get_published(self, exercise_id: uuid.UUID) -> Exercise | None:
        row = self._session.get(ExerciseRow, exercise_id)
        return _to_entity(row) if row and row.publicado else None
