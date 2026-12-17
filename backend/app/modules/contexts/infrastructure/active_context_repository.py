import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.orm import Session

from app.modules.contexts.domain.entities import ActiveContext, ContextEvent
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

    def registrar_acuse(self, evento: ContextEvent) -> tuple[datetime, bool, bool | None]:
        parametros = {
            "usuario": evento.user_id, "id": evento.event_id, "contexto": evento.context_id,
            "origen": evento.source, "instante": evento.occurred_at,
        }
        recepcion = self._session.scalar(text("""
            INSERT INTO operacion_idempotente
                (usuario_id, operacion_id, tipo_operacion, recurso_id, huella)
            VALUES (:usuario, :id, 'CONTEXT_EVENT', :id,
                    huella_contexto(:id, :contexto, :origen, :instante))
            ON CONFLICT DO NOTHING RETURNING fecha_creacion
        """), parametros)
        if recepcion is not None:
            return recepcion, True, True
        fecha, coincide = self._session.execute(text("""
            SELECT coalesce(a.fecha_recepcion, o.fecha_creacion),
                   (o.tipo_operacion = 'CONTEXT_EVENT' OR a.operacion_id IS NOT NULL)
                   AND CASE WHEN a.operacion_id IS NOT NULL THEN a.huella ELSE o.huella END
                       = huella_contexto(:id, :contexto, :origen, :instante)
            FROM operacion_idempotente o
            LEFT JOIN acuse_contexto_0003 a USING (usuario_id, operacion_id)
            WHERE usuario_id = :usuario AND operacion_id = :id
        """), parametros).one()
        return fecha, False, coincide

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
