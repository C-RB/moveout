import uuid
from datetime import datetime

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.usage.domain.entities import CoverageEvent, StoredCoverageEvent
from app.modules.usage.infrastructure.models import CoverageEventRow


def _columns(event: CoverageEvent) -> dict:
    return {
        "evento_cobertura_id": event.event_id,
        "usuario_id": event.user_id,
        "paquete_app": event.app_package,
        "inicio_intervalo": event.interval_start,
        "fin_intervalo": event.interval_end,
        "estado_monitoreo": event.monitoring,
        "motivo": event.reason,
        "version_configuracion": event.config_version,
        "fecha_ocurrencia": event.occurred_at,
    }


def _to_entity(row: CoverageEventRow) -> CoverageEvent:
    return CoverageEvent(
        event_id=row.evento_cobertura_id,
        user_id=row.usuario_id,
        app_package=row.paquete_app,
        interval_start=row.inicio_intervalo,
        interval_end=row.fin_intervalo,
        monitoring=row.estado_monitoreo,
        reason=row.motivo,
        config_version=row.version_configuracion,
        occurred_at=row.fecha_ocurrencia,
    )


class SqlCoverageRepository:
    def __init__(self, session: Session):
        self._session = session

    def add(self, event: CoverageEvent) -> datetime | None:
        # Insertar sin consultar antes evita que dos reintentos simultáneos choquen.
        statement = (
            insert(CoverageEventRow)
            .values(**_columns(event))
            .on_conflict_do_nothing()
            .returning(CoverageEventRow.fecha_recepcion)
        )
        return self._session.execute(statement).scalar_one_or_none()

    def get(self, event_id: uuid.UUID) -> StoredCoverageEvent:
        row = self._session.get_one(CoverageEventRow, event_id)
        return StoredCoverageEvent(_to_entity(row), row.fecha_recepcion)
