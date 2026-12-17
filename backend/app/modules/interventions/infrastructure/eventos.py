import uuid
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.interventions.domain.entities import Intervention, InterventionEvent
from app.shared.acknowledgement import Acknowledgement
from app.shared.database import bloquear_usuario
from app.shared.errors import ApiError


class EventosIntervenciones:
    def __init__(self, sesion: Session):
        self._sesion = sesion

    def bloquear(self, usuario: uuid.UUID) -> None:
        bloquear_usuario(self._sesion, usuario)

    def registrar(self, evento: InterventionEvent) -> Acknowledgement:
        parametros = {
            "usuario": evento.user_id, "id": evento.event_id, "intervencion": evento.intervention_id,
            "instante": evento.occurred_at, "accion": evento.action, "nivel": evento.applied_level,
        }
        recepcion = self._sesion.scalar(text("""
            INSERT INTO operacion_idempotente (usuario_id, operacion_id, tipo_operacion, recurso_id)
            VALUES (:usuario, :id, 'INTERVENTION_EVENT', :intervencion)
            ON CONFLICT DO NOTHING RETURNING fecha_creacion
        """), parametros)
        if recepcion is None:
            # El evento conserva los campos originales, incluida la omisión del nivel.
            anterior = self._sesion.scalar(text("""
                SELECT o.fecha_creacion FROM operacion_idempotente o
                  JOIN evento_intervencion e ON e.usuario_id = o.usuario_id AND e.evento_id = o.operacion_id
                 WHERE o.usuario_id = :usuario AND o.operacion_id = :id
                   AND o.tipo_operacion = 'INTERVENTION_EVENT' AND e.intervencion_id = :intervencion
                   AND e.fecha_ocurrencia = :instante AND e.accion = :accion
                   AND e.nivel_aplicado IS NOT DISTINCT FROM :nivel
            """), parametros)
            if anterior is None:
                raise ApiError(409, "IDEMPOTENCY_CONFLICT")
            return Acknowledgement(evento.event_id, "DUPLICATE", anterior.astimezone(UTC))

        self._sesion.execute(text("""
            INSERT INTO evento_intervencion
                (usuario_id, evento_id, intervencion_id, fecha_ocurrencia, accion, nivel_aplicado)
            VALUES (:usuario, :id, :intervencion, :instante, :accion, :nivel)
        """), parametros)
        return Acknowledgement(evento.event_id, "ACCEPTED", recepcion.astimezone(UTC))

    def zona_pendiente_vigente(self, usuario: uuid.UUID, instante: datetime) -> str | None:
        return self._sesion.scalar(text("""
            SELECT zona_horaria FROM configuracion_pendiente
             WHERE usuario_id = :usuario AND vigente_desde <= :instante
        """), {"usuario": usuario, "instante": instante})

    def actualizar(self, usuario: uuid.UUID, intervencion: Intervention) -> None:
        self._sesion.execute(text("""
            UPDATE intervencion SET estado_intervencion = :estado, nivel_aplicado = :nivel,
                   aplazamientos = :cantidad, reanudar_en = :reanudar, limitada_hasta = :fin
             WHERE usuario_id = :usuario AND intervencion_id = :id
        """), {
            "usuario": usuario, "id": intervencion.id, "estado": intervencion.state,
            "nivel": intervencion.applied_level, "cantidad": intervencion.postponements,
            "reanudar": intervencion.resume_at, "fin": intervencion.limited_until,
        })
