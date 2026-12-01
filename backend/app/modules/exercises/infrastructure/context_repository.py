import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.exercises.infrastructure.models import context_activity_table, context_table


class SqlContextRepository:
    def __init__(self, session: Session):
        self._session = session

    def categories_of(self, user_id: uuid.UUID, context_id: uuid.UUID) -> set[str] | None:
        owned = self._session.execute(
            select(context_table.c.contexto_id).where(
                context_table.c.contexto_id == context_id,
                context_table.c.usuario_id == user_id,
            )
        ).first()
        if owned is None:
            return None
        return set(
            self._session.scalars(
                select(context_activity_table.c.tipo_actividad).where(
                    context_activity_table.c.contexto_id == context_id
                )
            )
        )

    def ids_by_category(self, user_id: uuid.UUID) -> dict[str, list[uuid.UUID]]:
        query = (
            select(context_activity_table.c.tipo_actividad, context_table.c.contexto_id)
            .join(
                context_table,
                context_table.c.contexto_id == context_activity_table.c.contexto_id,
            )
            .where(context_table.c.usuario_id == user_id)
            .order_by(context_table.c.contexto_id)
        )
        ids: dict[str, list[uuid.UUID]] = {}
        for category, context_id in self._session.execute(query):
            ids.setdefault(category, []).append(context_id)
        return ids
