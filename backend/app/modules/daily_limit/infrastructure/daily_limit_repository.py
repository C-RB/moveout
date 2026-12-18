import uuid
from datetime import datetime

from sqlalchemy import insert, select, text
from sqlalchemy.orm import Session

from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues, PendingLimit
from app.modules.daily_limit.domain.rules import DEFAULT_TIME_ZONE
from app.modules.daily_limit.infrastructure.models import (
    DailyLimitAppRow,
    DailyLimitRow,
    PendingLimitAppRow,
    PendingLimitRow,
)
from app.shared.database import bloquear_usuario


def _values(row: DailyLimitRow | PendingLimitRow) -> DailyLimitValues:
    return DailyLimitValues(
        app_packages=[app.paquete_app for app in row.apps],
        base_minutes=row.minutos_base,
        reset_time=row.hora_reinicio,
        extensions_enabled=row.extensiones_habilitadas,
        max_daily_extensions=row.max_extensiones_diarias,
    )


def _to_entity(row: DailyLimitRow) -> DailyLimit:
    pending = None
    if row.pending is not None:
        pending = PendingLimit(values=_values(row.pending), effective_from=row.pending.vigente_desde)
    return DailyLimit(
        values=_values(row),
        version=row.version_registro,
        updated_at=row.fecha_actualizacion,
        effective_from=row.configuracion_vigente_desde,
        pending=pending,
    )


class SqlDailyLimitRepository:
    def __init__(self, session: Session):
        self._session = session

    def lock_user(self, user_id: uuid.UUID) -> None:
        bloquear_usuario(self._session, user_id)

    def incrementar_configuracion(self, user_id: uuid.UUID) -> None:
        self._session.execute(text("SELECT incrementar_configuracion(:usuario)"), {"usuario": user_id})

    def get(self, user_id: uuid.UUID) -> DailyLimit | None:
        query = select(DailyLimitRow).where(DailyLimitRow.usuario_id == user_id)
        # populate_existing: tras aplicar la pendiente con SQL, la sesión no debe devolver la fila vieja.
        row = self._session.scalars(query.execution_options(populate_existing=True)).first()
        return _to_entity(row) if row else None

    def apply_pending(self, user_id: uuid.UUID, now: datetime) -> bool:
        parametros = {"usuario": user_id, "ahora": now}
        # El UPDATE dispara tocar_registro: la versión sube porque cambió la configuración vigente.
        aplicada = self._session.execute(
            text(
                """UPDATE limite_diario l
                      SET configuracion_vigente_desde = p.vigente_desde,
                          minutos_base = p.minutos_base,
                          hora_reinicio = p.hora_reinicio,
                          extensiones_habilitadas = p.extensiones_habilitadas,
                          max_extensiones_diarias = p.max_extensiones_diarias
                     FROM limite_diario_pendiente p
                    WHERE p.usuario_id = l.usuario_id
                      AND l.usuario_id = :usuario
                      AND p.vigente_desde <= :ahora"""
            ),
            parametros,
        ).rowcount
        if not aplicada:
            return False
        self._session.execute(text("DELETE FROM limite_diario_app WHERE usuario_id = :usuario"), parametros)
        self._session.execute(
            text(
                """INSERT INTO limite_diario_app (usuario_id, paquete_app)
                   SELECT usuario_id, paquete_app FROM limite_diario_pendiente_app WHERE usuario_id = :usuario"""
            ),
            parametros,
        )
        # Borra también sus apps (ON DELETE CASCADE).
        self._session.execute(text("DELETE FROM limite_diario_pendiente WHERE usuario_id = :usuario"), parametros)
        return True

    def time_zone(self, user_id: uuid.UUID, at: datetime) -> str:
        zona = self._session.scalar(
            text("""
                SELECT COALESCE(p.zona_horaria, c.zona_horaria)
                  FROM configuracion c
                  LEFT JOIN configuracion_pendiente p
                    ON p.usuario_id = c.usuario_id AND p.vigente_desde <= :instante
                 WHERE c.usuario_id = :usuario
            """),
            {"usuario": user_id, "instante": at},
        )
        return zona or DEFAULT_TIME_ZONE

    def create(self, user_id: uuid.UUID, values: DailyLimitValues) -> None:
        self._session.execute(
            insert(DailyLimitRow).values(
                usuario_id=user_id,
                minutos_base=values.base_minutes,
                hora_reinicio=values.reset_time,
                extensiones_habilitadas=values.extensions_enabled,
                max_extensiones_diarias=values.max_daily_extensions,
            )
        )
        self._write_apps(DailyLimitAppRow, user_id, values.app_packages)

    def schedule(self, user_id: uuid.UUID, pending: PendingLimit | None, expected_version: int) -> bool:
        parametros = {"usuario": user_id, "version": expected_version}
        # La pendiente es parte del recurso: tocar_registro sube la versión aunque no cambie ninguna columna.
        tocada = self._session.execute(
            text(
                """UPDATE limite_diario SET configuracion_vigente_desde = CASE
                           WHEN version_registro = 1 THEN coalesce(configuracion_vigente_desde, fecha_actualizacion)
                           ELSE configuracion_vigente_desde
                        END
                    WHERE usuario_id = :usuario AND version_registro = :version"""
            ),
            parametros,
        ).rowcount
        if not tocada:
            return False
        self._session.execute(text("DELETE FROM limite_diario_pendiente WHERE usuario_id = :usuario"), parametros)
        if pending is not None:
            values = pending.values
            self._session.execute(
                insert(PendingLimitRow).values(
                    usuario_id=user_id,
                    minutos_base=values.base_minutes,
                    hora_reinicio=values.reset_time,
                    extensiones_habilitadas=values.extensions_enabled,
                    max_extensiones_diarias=values.max_daily_extensions,
                    vigente_desde=pending.effective_from,
                )
            )
            self._write_apps(PendingLimitAppRow, user_id, values.app_packages)
        return True

    def _write_apps(self, model: type[DailyLimitAppRow | PendingLimitAppRow], user_id, packages) -> None:
        if packages:
            self._session.execute(
                insert(model), [{"usuario_id": user_id, "paquete_app": package} for package in packages]
            )
