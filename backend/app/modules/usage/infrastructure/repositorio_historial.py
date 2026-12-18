import uuid
from datetime import datetime

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from app.modules.usage.domain.entities import UsageEvent
from app.modules.usage.infrastructure.models import EventoUsoRow


def _to_entity(fila: EventoUsoRow) -> UsageEvent:
    return UsageEvent(
        event_id=fila.evento_uso_id,
        occurred_at=fila.fecha_ocurrencia,
        app_package=fila.paquete_app,
        session_started_at=fila.inicio_sesion,
        session_ended_at=fila.fin_sesion,
        usage_seconds=int(fila.segundos_uso),
        openings=int(fila.aperturas),
        config_version=int(fila.version_configuracion),
        received_at=fila.fecha_recepcion,
        local_intervention_id=fila.intervencion_local_id,
    )


class RepositorioSqlHistorialUso:
    def __init__(self, sesion: Session):
        self._sesion = sesion

    def buscar(
        self,
        usuario_id: uuid.UUID,
        desde: datetime,
        hasta: datetime,
        paquete: str | None,
        posicion: tuple[datetime, uuid.UUID] | None,
        limite: int,
    ) -> list[UsageEvent]:
        consulta = select(EventoUsoRow).where(
            EventoUsoRow.usuario_id == usuario_id,
            EventoUsoRow.inicio_sesion >= desde,
            EventoUsoRow.inicio_sesion < hasta,
        )
        if paquete is not None:
            consulta = consulta.where(EventoUsoRow.paquete_app == paquete)
        if posicion is not None:
            consulta = consulta.where(tuple_(EventoUsoRow.inicio_sesion, EventoUsoRow.evento_uso_id) < posicion)
        consulta = consulta.order_by(EventoUsoRow.inicio_sesion.desc(), EventoUsoRow.evento_uso_id.desc())
        return [_to_entity(fila) for fila in self._sesion.scalars(consulta.limit(limite))]
