import uuid
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.delivery.domain.entities import EventoEntrega, EventoEntregaGuardado
from app.modules.delivery.infrastructure.models import EventoEntregaRow
from app.shared.database import bloquear_usuario


def _columnas(evento: EventoEntrega) -> dict:
    return {
        "evento_entrega_id": evento.event_id,
        "intervencion_id": evento.intervencion_id,
        "canal": evento.canal,
        "desenlace_entrega": evento.desenlace,
        "nivel_solicitado": evento.nivel_solicitado,
        "nivel_aplicado": evento.nivel_aplicado,
        "motivo": evento.motivo,
        "fecha_ocurrencia": evento.occurred_at,
    }


def _a_entidad(fila: EventoEntregaRow) -> EventoEntrega:
    return EventoEntrega(
        event_id=fila.evento_entrega_id,
        intervencion_id=fila.intervencion_id,
        occurred_at=fila.fecha_ocurrencia,
        canal=fila.canal,
        desenlace=fila.desenlace_entrega,
        nivel_solicitado=fila.nivel_solicitado,
        nivel_aplicado=fila.nivel_aplicado,
        motivo=fila.motivo,
    )


class RepositorioSqlEntregas:
    def __init__(self, sesion: Session):
        self._sesion = sesion

    def bloquear_usuario(self, usuario_id: uuid.UUID) -> None:
        bloquear_usuario(self._sesion, usuario_id)

    def existe_intervencion(self, usuario_id: uuid.UUID, intervencion_id: uuid.UUID) -> bool:
        consulta = text("SELECT 1 FROM intervencion WHERE intervencion_id = :id AND usuario_id = :usuario")
        return self._sesion.execute(consulta, {"id": intervencion_id, "usuario": usuario_id}).first() is not None

    def agregar(self, evento: EventoEntrega) -> datetime | None:
        consulta = (
            insert(EventoEntregaRow)
            .values(**_columnas(evento))
            .on_conflict_do_nothing()
            .returning(EventoEntregaRow.fecha_recepcion)
        )
        return self._sesion.execute(consulta).scalar_one_or_none()

    def obtener(self, event_id: uuid.UUID) -> EventoEntregaGuardado:
        fila = self._sesion.get_one(EventoEntregaRow, event_id)
        return EventoEntregaGuardado(_a_entidad(fila), fila.fecha_recepcion)

    def ultimo_desenlace(self, intervencion_id: uuid.UUID) -> str:
        consulta = (
            select(EventoEntregaRow.desenlace_entrega)
            .where(EventoEntregaRow.intervencion_id == intervencion_id)
            .order_by(EventoEntregaRow.fecha_ocurrencia.desc(), EventoEntregaRow.fecha_recepcion.desc())
            .limit(1)
        )
        return self._sesion.execute(consulta).scalar_one()
