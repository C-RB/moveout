import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import and_, column, insert, or_, select, table, text
from sqlalchemy.orm import Session

from app.modules.accounts.infrastructure.models import ConfigurationRow
from app.modules.usage.domain.entities import EventoUso, UsoRegistrado
from app.modules.usage.infrastructure.models import EventoUsoRow
from app.modules.usage.infrastructure.repositorio_historial import _to_entity
from app.shared.database import bloquear_usuario


class RepositorioSqlLoteUso:
    def __init__(self, sesion: Session):
        self._sesion = sesion

    def bloquear(self, usuario: uuid.UUID) -> datetime:
        bloquear_usuario(self._sesion, usuario)
        # #09/#10 actualizan configuración bajo este mismo bloqueo de fila.
        self._sesion.scalar(select(ConfigurationRow.user_id).where(
            ConfigurationRow.user_id == usuario,
        ).with_for_update())
        return self._sesion.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)

    def registrados(self, usuario, ids, locales) -> list[UsoRegistrado]:
        intervencion = table("intervencion", column("intervencion_id"), column("usuario_id"), column("evento_uso_id"))
        filas = self._sesion.execute(
            select(EventoUsoRow, intervencion.c.intervencion_id).outerjoin(
                intervencion, and_(
                    intervencion.c.usuario_id == EventoUsoRow.usuario_id,
                    intervencion.c.evento_uso_id == EventoUsoRow.evento_uso_id,
                ),
            ).where(
                EventoUsoRow.usuario_id == usuario,
                or_(EventoUsoRow.evento_uso_id.in_(ids), EventoUsoRow.intervencion_local_id.in_(locales)),
            )
        )
        return [
            UsoRegistrado(_to_entity(fila), fila.fecha_recepcion.astimezone(UTC), intervencion, fila.reconciliacion is not None)
            for fila, intervencion in filas
        ]

    def historial(self, usuario, apps, largas, descanso, desde, hasta) -> list[EventoUso]:
        if not apps:
            return []
        # El corte anterior solo se extiende si una sesión larga pudo continuar antes del rango.
        consulta = text("""
            WITH previas AS (
                SELECT paquete_app, inicio_sesion,
                       max(fin_sesion) OVER (
                           PARTITION BY paquete_app ORDER BY inicio_sesion, evento_uso_id
                           ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
                       ) AS fin_previo
                  FROM evento_uso
                 WHERE usuario_id = :usuario AND paquete_app = ANY(:largas)
                   AND inicio_sesion < :desde AND fecha_ocurrencia <= :hasta AND segundos_uso > 0
            ), cortes AS (
                SELECT paquete_app, max(inicio_sesion) AS inicio
                  FROM previas
                 WHERE fin_previo IS NULL OR inicio_sesion - fin_previo > :descanso
                 GROUP BY paquete_app
            )
            SELECT e.* FROM evento_uso e LEFT JOIN cortes c USING (paquete_app)
             WHERE e.usuario_id = :usuario AND e.paquete_app = ANY(:apps)
               AND e.inicio_sesion <= :hasta AND e.fecha_ocurrencia <= :hasta AND e.segundos_uso > 0
               AND e.fin_sesion >= coalesce(c.inicio, :desde)
        """)
        filas = self._sesion.scalars(select(EventoUsoRow).from_statement(consulta), {
            "usuario": usuario, "apps": sorted(apps), "largas": sorted(largas),
            "descanso": timedelta(minutes=descanso), "desde": desde, "hasta": hasta,
        })
        return [_to_entity(fila) for fila in filas]

    def recompensas(self, usuario, dias, hasta) -> dict[date, list[tuple[datetime, int]]]:
        if not dias:
            return {}
        filas = self._sesion.execute(text("""
            SELECT dia_logico, fecha_otorgamiento, minutos
              FROM recompensa
             WHERE usuario_id = :usuario AND dia_logico = ANY(:dias) AND fecha_otorgamiento <= :hasta
        """), {"usuario": usuario, "dias": sorted(dias), "hasta": hasta})
        por_dia = defaultdict(list)
        for dia, fecha, minutos in filas:
            por_dia[dia].append((fecha, minutos))
        return por_dia

    def activas(self, usuario, apps) -> tuple[set[str], dict[str, datetime]]:
        filas = self._sesion.execute(text("""
            SELECT e.paquete_app, i.estado_intervencion, i.limitada_hasta
              FROM intervencion i JOIN evento_uso e USING (usuario_id, evento_uso_id)
             WHERE i.usuario_id = :usuario AND e.paquete_app = ANY(:apps)
               AND (i.estado_intervencion IN ('PENDING', 'POSTPONED', 'LIMITED')
                 OR (i.estado_intervencion = 'PAUSE_ACCEPTED'
                     AND (NOT EXISTS (SELECT 1 FROM pausa p WHERE p.intervencion_id = i.intervencion_id)
                          OR EXISTS (SELECT 1 FROM pausa p WHERE p.intervencion_id = i.intervencion_id
                                     AND p.estado_pausa = 'STARTED'))))
        """), {"usuario": usuario, "apps": sorted(apps)})
        activas, limitadas = set(), {}
        for paquete, estado, hasta in filas:
            if estado == "LIMITED":
                limitadas[paquete] = max(limitadas.get(paquete, hasta), hasta)
            else:
                activas.add(paquete)
        return activas, limitadas

    def guardar(self, usuario, recepcion, eventos, intervenciones) -> None:
        if eventos:
            self._sesion.execute(insert(EventoUsoRow), [
                {
                    "usuario_id": usuario, "evento_uso_id": e.event_id, "paquete_app": e.app_package,
                    "fecha_ocurrencia": e.occurred_at, "inicio_sesion": e.session_started_at,
                    "fin_sesion": e.session_ended_at, "segundos_uso": e.usage_seconds,
                    "aperturas": e.openings, "version_configuracion": e.config_version,
                    "fecha_recepcion": recepcion, "intervencion_local_id": e.local_intervention_id,
                    "reconciliacion": evaluacion,
                }
                for e, evaluacion in eventos
            ])
        if intervenciones:
            self._sesion.execute(text("""
                INSERT INTO intervencion (usuario_id, evento_uso_id, intervencion_id, por_limite_diario,
                                         nivel_solicitado, nivel_aplicado)
                VALUES (:usuario, :evento, :intervencion, :limite, :nivel, :nivel)
            """), [
                {"usuario": usuario, "evento": evento, "intervencion": intervencion, "limite": limite, "nivel": nivel}
                for evento, intervencion, limite, nivel, _ in intervenciones
            ])
        enlaces = [
            {"intervencion": intervencion, "regla": regla}
            for _, intervencion, _, _, reglas in intervenciones for regla in reglas
        ]
        if enlaces:
            self._sesion.execute(text("""
                INSERT INTO intervencion_regla (intervencion_id, regla_id) VALUES (:intervencion, :regla)
            """), enlaces)
