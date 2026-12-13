import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.pauses.infrastructure.models import intervention_table


class SqlInterventionReader:
    def __init__(self, session: Session):
        self._session = session

    def state_of(self, user_id: uuid.UUID, intervention_id: uuid.UUID) -> str | None:
        query = select(intervention_table.c.estado_intervencion).where(
            intervention_table.c.intervencion_id == intervention_id,
            intervention_table.c.usuario_id == user_id,
        )
        return self._session.scalar(query)
