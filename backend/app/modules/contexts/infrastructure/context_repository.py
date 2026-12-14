import uuid

from sqlalchemy import delete, func, insert, select, tuple_, update
from sqlalchemy.orm import Session

from app.modules.contexts.domain.entities import Context, ContextValues, Location
from app.modules.contexts.infrastructure.models import (
    ContextActivityRow,
    ContextLocationRow,
    ContextRow,
)
from app.shared.models import IdempotentOperationRow

OPERATION_TYPE = "CONTEXT_CREATE"


def _to_entity(row: ContextRow) -> Context:
    location = None
    if row.ubicacion is not None:
        location = Location(
            latitude=float(row.ubicacion.latitud),
            longitude=float(row.ubicacion.longitud),
            radius_meters=row.ubicacion.radio_metros,
        )
    values = ContextValues(
        name=row.nombre,
        icon=row.icono,
        location=location,
        auto_activation=row.activacion_automatica,
        allowed_activity_types=[item.tipo_actividad for item in row.tipos_actividad],
    )
    return Context(
        id=row.contexto_id,
        user_id=row.usuario_id,
        values=values,
        version=row.version_registro,
        updated_at=row.fecha_actualizacion,
    )


class SqlContextRepository:
    def __init__(self, session: Session):
        self._session = session

    def lock_user(self, user_id: uuid.UUID) -> None:
        self._session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(user_id), 0))))

    def find(
        self, user_id: uuid.UUID, after: tuple[str, uuid.UUID] | None, limit: int
    ) -> list[Context]:
        query = select(ContextRow).where(ContextRow.usuario_id == user_id)
        if after is not None:
            query = query.where(tuple_(ContextRow.nombre, ContextRow.contexto_id) > after)
        query = query.order_by(ContextRow.nombre, ContextRow.contexto_id).limit(limit)
        return [_to_entity(row) for row in self._session.scalars(query)]

    def get(self, user_id: uuid.UUID, context_id: uuid.UUID) -> Context | None:
        row = self._session.get(ContextRow, context_id, populate_existing=True)
        if row is None or row.usuario_id != user_id:
            return None
        return _to_entity(row)

    def get_by_operation(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> Context | None:
        operation = self._session.get(IdempotentOperationRow, (user_id, operation_id))
        if operation is None or operation.tipo_operacion != OPERATION_TYPE:
            return None
        return self.get(user_id, operation.recurso_id)

    def operation_exists(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> bool:
        return self._session.get(IdempotentOperationRow, (user_id, operation_id)) is not None

    def add(self, context: Context, operation_id: uuid.UUID) -> None:
        # La fecha y la versión las pone la base (DEFAULT now() y DEFAULT 1).
        self._session.execute(
            insert(ContextRow).values(
                contexto_id=context.id,
                usuario_id=context.user_id,
                nombre=context.values.name,
                icono=context.values.icon,
                activacion_automatica=context.values.auto_activation,
            )
        )
        self._write_location(context.id, context.values.location)
        self._write_activities(context.id, context.values.allowed_activity_types)
        self._session.execute(
            insert(IdempotentOperationRow).values(
                usuario_id=context.user_id,
                operacion_id=operation_id,
                tipo_operacion=OPERATION_TYPE,
                recurso_id=context.id,
            )
        )
        self._session.flush()

    def replace(self, context: Context, expected_version: int) -> bool:
        # Filtrar por versión hace atómico el If-Match.
        statement = (
            update(ContextRow)
            .where(
                ContextRow.contexto_id == context.id,
                ContextRow.usuario_id == context.user_id,
                ContextRow.version_registro == expected_version,
            )
            .values(
                nombre=context.values.name,
                icono=context.values.icon,
                activacion_automatica=context.values.auto_activation,
            )
        )
        if self._session.execute(statement).rowcount == 0:
            return False
        self._session.execute(
            delete(ContextLocationRow).where(ContextLocationRow.contexto_id == context.id)
        )
        self._session.execute(
            delete(ContextActivityRow).where(ContextActivityRow.contexto_id == context.id)
        )
        self._write_location(context.id, context.values.location)
        self._write_activities(context.id, context.values.allowed_activity_types)
        return True

    def delete(self, user_id: uuid.UUID, context_id: uuid.UUID, expected_version: int) -> bool:
        statement = delete(ContextRow).where(
            ContextRow.contexto_id == context_id,
            ContextRow.usuario_id == user_id,
            ContextRow.version_registro == expected_version,
        )
        return self._session.execute(statement).rowcount > 0

    def _write_location(self, context_id: uuid.UUID, location: Location | None) -> None:
        if location is None:
            return
        self._session.execute(
            insert(ContextLocationRow).values(
                contexto_id=context_id,
                latitud=location.latitude,
                longitud=location.longitude,
                radio_metros=location.radius_meters,
            )
        )

    def _write_activities(self, context_id: uuid.UUID, activities: list[str]) -> None:
        if not activities:
            return
        self._session.execute(
            insert(ContextActivityRow),
            [
                {"contexto_id": context_id, "tipo_actividad": activity}
                for activity in activities
            ],
        )
