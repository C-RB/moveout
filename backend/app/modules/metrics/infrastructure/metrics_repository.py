import uuid
from datetime import datetime, time

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.metrics.domain.repositories import (
    CoverageRow,
    ExtensionRow,
    InterventionRow,
    MovementRow,
    UsageRow,
)

DEFAULT_TIME_ZONE = "America/Santiago"
DEFAULT_RESET_TIME = time(0, 0)


class SqlMetricsRepository:
    def __init__(self, session: Session):
        self._session = session

    def timezone_config(self, user_id: uuid.UUID) -> tuple[str, time]:
        row = self._session.execute(
            text(
                "SELECT c.zona_horaria, COALESCE(l.hora_reinicio, TIME '00:00') AS hora_reinicio "
                "FROM configuracion c "
                "LEFT JOIN limite_diario l ON l.usuario_id = c.usuario_id "
                "WHERE c.usuario_id = :user"
            ),
            {"user": user_id},
        ).mappings().first()
        if row is None:
            return DEFAULT_TIME_ZONE, DEFAULT_RESET_TIME
        return row["zona_horaria"], row["hora_reinicio"]

    def usage_rows(self, user_id: uuid.UUID, start: datetime, end: datetime) -> list[UsageRow]:
        rows = self._session.execute(
            text(
                "SELECT fecha_ocurrencia, paquete_app, segundos_uso, aperturas, "
                "       EXTRACT(EPOCH FROM (fin_sesion - inicio_sesion)) AS session_seconds "
                "FROM evento_uso "
                "WHERE usuario_id = :user AND fecha_ocurrencia >= :start AND fecha_ocurrencia < :end "
                "ORDER BY fecha_ocurrencia"
            ),
            {"user": user_id, "start": start, "end": end},
        ).mappings()
        return [
            UsageRow(
                occurred_at=row["fecha_ocurrencia"],
                app_package=row["paquete_app"],
                usage_seconds=int(row["segundos_uso"]),
                openings=int(row["aperturas"]),
                session_seconds=float(row["session_seconds"]),
            )
            for row in rows
        ]

    def movement_rows(self, user_id: uuid.UUID, start: datetime, end: datetime) -> list[MovementRow]:
        rows = self._session.execute(
            text(
                "SELECT rp.fecha_ocurrencia, rp.segundos_activos "
                "FROM resultado_pausa rp "
                "JOIN pausa p ON p.pausa_id = rp.pausa_id "
                "WHERE p.usuario_id = :user AND rp.desenlace_pausa = 'COMPLETED' "
                "  AND rp.fecha_ocurrencia >= :start AND rp.fecha_ocurrencia < :end "
                "ORDER BY rp.fecha_ocurrencia"
            ),
            {"user": user_id, "start": start, "end": end},
        ).mappings()
        return [
            MovementRow(occurred_at=row["fecha_ocurrencia"], active_seconds=row["segundos_activos"])
            for row in rows
        ]

    def intervention_rows(
        self, user_id: uuid.UUID, start: datetime, end: datetime
    ) -> list[InterventionRow]:
        rows = self._session.execute(
            text(
                "SELECT fecha_creacion, estado_intervencion, aplazamientos "
                "FROM intervencion "
                "WHERE usuario_id = :user AND fecha_creacion >= :start AND fecha_creacion < :end "
                "ORDER BY fecha_creacion"
            ),
            {"user": user_id, "start": start, "end": end},
        ).mappings()
        return [
            InterventionRow(
                occurred_at=row["fecha_creacion"],
                state=row["estado_intervencion"],
                postponements=row["aplazamientos"],
            )
            for row in rows
        ]

    def extension_rows(
        self, user_id: uuid.UUID, start: datetime, end: datetime
    ) -> list[ExtensionRow]:
        rows = self._session.execute(
            text(
                "SELECT fecha_otorgamiento, origen_recompensa, minutos "
                "FROM recompensa "
                "WHERE usuario_id = :user AND fecha_otorgamiento >= :start AND fecha_otorgamiento < :end "
                "ORDER BY fecha_otorgamiento"
            ),
            {"user": user_id, "start": start, "end": end},
        ).mappings()
        return [
            ExtensionRow(
                occurred_at=row["fecha_otorgamiento"],
                source=row["origen_recompensa"],
                minutes=row["minutos"],
            )
            for row in rows
        ]

    def roulette_spins(self, user_id: uuid.UUID, start: datetime, end: datetime) -> int:
        return self._session.execute(
            text(
                "SELECT COUNT(*) "
                "FROM giro_ruleta g "
                "JOIN intervencion i ON i.intervencion_id = g.intervencion_id "
                "WHERE i.usuario_id = :user AND g.fecha_ocurrencia >= :start AND g.fecha_ocurrencia < :end"
            ),
            {"user": user_id, "start": start, "end": end},
        ).scalar_one()

    def coverage_rows(
        self, user_id: uuid.UUID, start: datetime, end: datetime
    ) -> list[CoverageRow]:
        rows = self._session.execute(
            text(
                "SELECT inicio_intervalo, fin_intervalo, estado_monitoreo "
                "FROM evento_cobertura "
                "WHERE usuario_id = :user AND inicio_intervalo < :end AND fin_intervalo > :start "
                "ORDER BY inicio_intervalo"
            ),
            {"user": user_id, "start": start, "end": end},
        ).mappings()
        return [
            CoverageRow(
                interval_start=row["inicio_intervalo"],
                interval_end=row["fin_intervalo"],
                monitoring=row["estado_monitoreo"],
            )
            for row in rows
        ]
