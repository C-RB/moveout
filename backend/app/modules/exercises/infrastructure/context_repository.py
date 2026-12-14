import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.contexts.infrastructure.models import ContextActivityRow, ContextRow


class SqlContextRepository:
    def __init__(self, session: Session):
        self._session = session

    def categories_of(self, user_id: uuid.UUID, context_id: uuid.UUID) -> set[str] | None:
        row = self._session.get(ContextRow, context_id, populate_existing=True)
        if row is None or row.usuario_id != user_id:
            return None
        return {item.tipo_actividad for item in row.tipos_actividad}

    def ids_by_category(self, user_id: uuid.UUID) -> dict[str, list[uuid.UUID]]:
        query = (
            select(ContextActivityRow.tipo_actividad, ContextActivityRow.contexto_id)
            .join(ContextRow, ContextRow.contexto_id == ContextActivityRow.contexto_id)
            .where(ContextRow.usuario_id == user_id)
            .order_by(ContextActivityRow.contexto_id)
        )
        ids: dict[str, list[uuid.UUID]] = {}
        for category, context_id in self._session.execute(query):
            ids.setdefault(category, []).append(context_id)
        return ids
