import uuid
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues, PendingLimit
from app.modules.daily_limit.infrastructure.models import DailyLimitRow, PendingLimitRow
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
                      SET minutos_base = p.minutos_base,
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
