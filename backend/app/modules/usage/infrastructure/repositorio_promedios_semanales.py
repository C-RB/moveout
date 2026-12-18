import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.accounts.domain.entities import PendingTimeZone, UserConfiguration
from app.modules.accounts.infrastructure.repositories import SqlConfigurationRepository
from app.modules.daily_limit.domain.entities import DailyLimit
from app.modules.daily_limit.infrastructure.daily_limit_repository import SqlDailyLimitRepository
from app.modules.usage.domain.entities import CoverageEvent, EventoUso
from app.modules.usage.infrastructure.models import CoverageEventRow, EventoUsoRow


def _sesion_a_entidad(fila: EventoUsoRow) -> EventoUso:
    return EventoUso(
        event_id=fila.evento_uso_id,
        occurred_at=fila.fecha_ocurrencia,
        app_package=fila.paquete_app,
        session_started_at=fila.inicio_sesion,
        session_ended_at=fila.fin_sesion,
        usage_seconds=int(fila.segundos_uso),
        openings=int(fila.aperturas),
        config_version=int(fila.version_configuracion),
        local_intervention_id=fila.intervencion_local_id,
    )


def _cobertura_a_entidad(fila: CoverageEventRow) -> CoverageEvent:
    return CoverageEvent(
        event_id=fila.evento_cobertura_id,
        user_id=fila.usuario_id,
        app_package=fila.paquete_app,
        interval_start=fila.inicio_intervalo,
        interval_end=fila.fin_intervalo,
        monitoring=fila.estado_monitoreo,
        reason=fila.motivo,
        config_version=fila.version_configuracion,
        occurred_at=fila.fecha_ocurrencia,
    )


class RepositorioSqlPromediosSemanales:
    def __init__(self, sesion: Session):
        self._sesion = sesion

    def configuracion(
        self, usuario_id: uuid.UUID,
    ) -> tuple[UserConfiguration | None, PendingTimeZone | None, DailyLimit | None]:
        configuracion, pendiente = SqlConfigurationRepository(self._sesion).get_snapshot(usuario_id)
        limite = SqlDailyLimitRepository(self._sesion).get(usuario_id)
        return configuracion, pendiente, limite

    def sesiones(
        self,
        usuario_id: uuid.UUID,
        paquetes: list[str] | None,
        desde: datetime,
        hasta: datetime,
    ) -> list[EventoUso]:
        if paquetes is not None and not paquetes:
            return []
        consulta = select(EventoUsoRow).where(
            EventoUsoRow.usuario_id == usuario_id,
            EventoUsoRow.inicio_sesion < hasta,
            EventoUsoRow.fin_sesion > desde,
            EventoUsoRow.fin_sesion > EventoUsoRow.inicio_sesion,
        )
        if paquetes is not None:
            consulta = consulta.where(EventoUsoRow.paquete_app.in_(paquetes))
        consulta = consulta.order_by(EventoUsoRow.inicio_sesion, EventoUsoRow.evento_uso_id)
        return [_sesion_a_entidad(fila) for fila in self._sesion.scalars(consulta)]

    def coberturas(
        self,
        usuario_id: uuid.UUID,
        paquetes: list[str] | None,
        desde: datetime,
        hasta: datetime,
    ) -> list[CoverageEvent]:
        if paquetes is not None and not paquetes:
            return []
        consulta = select(CoverageEventRow).where(
            CoverageEventRow.usuario_id == usuario_id,
            CoverageEventRow.inicio_intervalo < hasta,
            CoverageEventRow.fin_intervalo > desde,
        )
        if paquetes is not None:
            consulta = consulta.where(CoverageEventRow.paquete_app.in_(paquetes))
        consulta = consulta.order_by(CoverageEventRow.inicio_intervalo, CoverageEventRow.evento_cobertura_id)
        return [_cobertura_a_entidad(fila) for fila in self._sesion.scalars(consulta)]
