import uuid
from dataclasses import asdict
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.privacy.domain.entities import ConsentEvent
from app.shared.database import bloquear_usuario


def _to_entity(fila) -> ConsentEvent:
    return ConsentEvent(
        event_id=fila.consentimiento_id,
        user_id=fila.usuario_id,
        purpose_code=fila.codigo_finalidad,
        text_version=fila.version_texto,
        state=fila.estado_consentimiento,
        occurred_at=fila.fecha_evento,
    )


class SqlConsentRepository:
    def __init__(self, session: Session):
        self._session = session

    def lock_user(self, user_id: uuid.UUID) -> None:
        bloquear_usuario(self._session, user_id)

    def vigentes(self, user_id: uuid.UUID, finalidad: str | None = None) -> list[ConsentEvent]:
        consulta = "SELECT * FROM consentimiento_vigente WHERE usuario_id = :usuario"
        if finalidad is not None:
            consulta += " AND codigo_finalidad = :finalidad"
        filas = self._session.execute(
            text(consulta + " ORDER BY codigo_finalidad"), {"usuario": user_id, "finalidad": finalidad}
        )
        return [_to_entity(fila) for fila in filas]

    def insertar(self, evento: ConsentEvent) -> datetime | None:
        return self._session.scalar(text("""
            INSERT INTO consentimiento (consentimiento_id, usuario_id, codigo_finalidad,
                                        version_texto, estado_consentimiento, fecha_evento)
            SELECT :event_id, :user_id, codigo_finalidad, version_texto, :state, :occurred_at
            FROM finalidad_version
            WHERE codigo_finalidad = :purpose_code AND version_texto = :text_version
            ON CONFLICT (consentimiento_id) DO NOTHING
            RETURNING fecha_recepcion
        """), asdict(evento))

    def buscar(self, event_id: uuid.UUID) -> tuple[ConsentEvent, datetime | None] | None:
        fila = self._session.execute(
            text("SELECT * FROM consentimiento WHERE consentimiento_id = :id"), {"id": event_id}
        ).one_or_none()
        return (_to_entity(fila), fila.fecha_recepcion) if fila else None

    def desactivar_ubicacion(self, user_id: uuid.UUID) -> None:
        parametros = {"usuario": user_id}
        contextos = self._session.execute(text("""
            UPDATE contexto SET activacion_automatica = false
            WHERE usuario_id = :usuario AND activacion_automatica
        """), parametros)
        seleccion = self._session.execute(text("""
            DELETE FROM contexto_activo WHERE usuario_id = :usuario AND origen = 'LOCATION'
        """), parametros)
        if contextos.rowcount or seleccion.rowcount:
            self._session.execute(text("SELECT incrementar_configuracion(:usuario)"), parametros)

    def retirar_seleccion_anterior(self, user_id: uuid.UUID) -> None:
        self._session.execute(text("""
            DELETE FROM contexto_activo a USING concesion_ubicacion u
            WHERE a.usuario_id = :usuario AND u.usuario_id = a.usuario_id
              AND a.origen = 'LOCATION' AND a.fecha_ocurrencia <= u.inicio
            RETURNING incrementar_configuracion(a.usuario_id)
        """), {"usuario": user_id})
