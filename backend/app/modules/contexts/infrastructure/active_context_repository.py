import uuid
from datetime import datetime

from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.orm import Session

from app.modules.contexts.domain.entities import ActiveContext, ContextEvent, StoredContextEvent
from app.modules.contexts.infrastructure.models import ActiveContextRow


class SqlActiveContextRepository:
    def __init__(self, session: Session):
        self._session = session

    def get(self, user_id: uuid.UUID) -> ActiveContext:
        row = self._session.get(ActiveContextRow, user_id, populate_existing=True)
        if row is None:
            return ActiveContext(context_id=None, source=None, occurred_at=None)
        return ActiveContext(
            context_id=row.contexto_id,
            source=row.origen,
            occurred_at=row.fecha_ocurrencia,
        )

    def stored_event(self, user_id: uuid.UUID) -> StoredContextEvent | None:
        row = self._session.get(ActiveContextRow, user_id, populate_existing=True)
        if row is None:
            return None
        return StoredContextEvent(
            event_id=row.evento_id,
            context_id=row.contexto_id,
            source=row.origen,
            occurred_at=row.fecha_ocurrencia,
            received_at=row.fecha_recepcion,
        )

    def upsert(self, user_id: uuid.UUID, event: ContextEvent, received_at: datetime) -> None:
        statement = (
            postgresql_insert(ActiveContextRow)
            .values(
                usuario_id=user_id,
                contexto_id=event.context_id,
                origen=event.source,
                evento_id=event.event_id,
                fecha_ocurrencia=event.occurred_at,
                fecha_recepcion=received_at,
            )
            .on_conflict_do_update(
                index_elements=[ActiveContextRow.usuario_id],
                set_={
                    "contexto_id": event.context_id,
                    "origen": event.source,
                    "evento_id": event.event_id,
                    "fecha_ocurrencia": event.occurred_at,
                    "fecha_recepcion": received_at,
                },
            )
        )
        self._session.execute(statement)
