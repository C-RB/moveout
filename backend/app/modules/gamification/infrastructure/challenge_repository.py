from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.modules.accounts.domain.entities import PendingTimeZone, UserConfiguration
from app.modules.accounts.infrastructure.repositories import SqlConfigurationRepository
from app.modules.daily_limit.domain.entities import DailyLimit
from app.modules.daily_limit.infrastructure.daily_limit_repository import SqlDailyLimitRepository
from app.modules.gamification.domain.challenges import ChallengeDefinition
from app.modules.gamification.domain.entities import (
    DesafioSemanalRegistrado,
    IntervencionRegistrada,
    PausaCompletadaRegistrada,
)
from app.modules.gamification.infrastructure.models import (
    ChallengeDefinitionRow,
    WeeklyChallengeRow,
)
from app.modules.usage.domain.entities import CoverageEvent, EventoUso
from app.modules.usage.infrastructure.repositorio_promedios_semanales import (
    RepositorioSqlPromediosSemanales,
)
from app.shared.database import bloquear_usuario


def _to_definition(row: ChallengeDefinitionRow) -> ChallengeDefinition:
    return ChallengeDefinition(
        code=row.codigo_desafio,
        name=row.nombre,
        condition=row.condicion,
        meta=row.meta,
    )


def _to_assignment(row) -> DesafioSemanalRegistrado:
    return DesafioSemanalRegistrado(
        id=row["desafio_semanal_id"],
        user_id=row["usuario_id"],
        code=row["codigo_desafio"],
        week_start=row["semana_inicio"],
        name=row["nombre"],
        condition=row["condicion"],
        target=row["meta"],
        current=row["avance_actual"],
        completed=row["completado"],
        completed_at=row["fecha_completado"],
    )


_ASSIGNMENT = """
    SELECT d.desafio_semanal_id, d.usuario_id, d.codigo_desafio, d.semana_inicio,
           d.avance_actual, d.completado, d.fecha_completado,
           f.nombre, f.condicion, f.meta
      FROM desafio_semanal d
      JOIN definicion_desafio f ON f.codigo_desafio = d.codigo_desafio
"""


class SqlChallengeRepository:
    def __init__(self, session: Session):
        self._session = session

    def bloquear_usuario(self, user_id: uuid.UUID) -> None:
        bloquear_usuario(self._session, user_id)

    def configuracion(
        self, user_id: uuid.UUID,
    ) -> tuple[UserConfiguration | None, PendingTimeZone | None, DailyLimit | None]:
        configuracion, pendiente = SqlConfigurationRepository(self._session).get_snapshot(user_id)
        limite = SqlDailyLimitRepository(self._session).get(user_id)
        return configuracion, pendiente, limite

    def definiciones(self) -> list[ChallengeDefinition]:
        filas = self._session.scalars(
            select(ChallengeDefinitionRow).order_by(ChallengeDefinitionRow.codigo_desafio)
        )
        return [_to_definition(fila) for fila in filas]

    def buscar_asignacion(
        self, user_id: uuid.UUID, week_start: date,
    ) -> DesafioSemanalRegistrado | None:
        fila = self._session.execute(
            text(_ASSIGNMENT + " WHERE d.usuario_id = :usuario AND d.semana_inicio = :semana"),
            {"usuario": user_id, "semana": week_start},
        ).mappings().first()
        return _to_assignment(fila) if fila else None

    def buscar_asignacion_por_id(
        self, user_id: uuid.UUID, assignment_id: uuid.UUID,
    ) -> DesafioSemanalRegistrado | None:
        fila = self._session.execute(
            text(_ASSIGNMENT + " WHERE d.usuario_id = :usuario AND d.desafio_semanal_id = :id"),
            {"usuario": user_id, "id": assignment_id},
        ).mappings().first()
        return _to_assignment(fila) if fila else None

    def codigo_semana_anterior(
        self, user_id: uuid.UUID, week_start: date,
    ) -> str | None:
        return self._session.scalar(
            text(
                """SELECT codigo_desafio FROM desafio_semanal
                    WHERE usuario_id = :usuario AND semana_inicio = :semana"""
            ),
            {"usuario": user_id, "semana": date.fromordinal(week_start.toordinal() - 7)},
        )

    def listar_historial(
        self, user_id: uuid.UUID, hasta_semana: date, antes_de_semana: date | None, limit: int,
    ) -> list[DesafioSemanalRegistrado]:
        parametros = {"usuario": user_id, "hasta": hasta_semana, "limite": limit}
        consulta = _ASSIGNMENT + " WHERE d.usuario_id = :usuario AND d.semana_inicio <= :hasta"
        if antes_de_semana is not None:
            consulta += " AND d.semana_inicio < :antes"
            parametros["antes"] = antes_de_semana
        consulta += " ORDER BY d.semana_inicio DESC, d.desafio_semanal_id DESC LIMIT :limite"
        filas = self._session.execute(text(consulta), parametros).mappings().all()
        return [_to_assignment(fila) for fila in filas]

    def crear_asignacion(
        self, user_id: uuid.UUID, week_start: date, code: str,
    ) -> DesafioSemanalRegistrado:
        assignment_id = uuid.uuid4()
        self._session.execute(
            text(
                """INSERT INTO desafio_semanal
                       (desafio_semanal_id, usuario_id, codigo_desafio, semana_inicio,
                        avance_actual, completado, fecha_completado)
                   VALUES (:id, :usuario, :codigo, :semana, 0, false, NULL)"""
            ),
            {"id": assignment_id, "usuario": user_id, "codigo": code, "semana": week_start},
        )
        self._session.flush()
        encontrada = self.buscar_asignacion(user_id, week_start)
        if encontrada is None:
            raise RuntimeError("No se pudo leer la asignación recién creada")
        return encontrada

    def actualizar_progreso(
        self, assignment_id: uuid.UUID, current: int, completed: bool,
        completed_at: datetime | None,
    ) -> None:
        self._session.execute(
            text(
                """UPDATE desafio_semanal
                      SET avance_actual = :avance, completado = :completado,
                          fecha_completado = :fecha
                    WHERE desafio_semanal_id = :id"""
            ),
            {
                "avance": current,
                "completado": completed,
                "fecha": completed_at,
                "id": assignment_id,
            },
        )

    def pausas_completadas(
        self, user_id: uuid.UUID, desde: datetime, hasta: datetime,
    ) -> list[PausaCompletadaRegistrada]:
        filas = self._session.execute(
            text(
                """SELECT p.pausa_id, r.resultado_pausa_id, r.fecha_ocurrencia,
                          p.intervencion_id, p.origen, p.tipo_pausa, p.giro_ruleta_id,
                          g.tipo_resultado AS giro_resultado,
                          g.tipo_pausa AS giro_tipo_pausa,
                          g.aceptado AS giro_aceptado,
                          g.descartado AS giro_descartado,
                          (gi.usuario_id IS NOT NULL) AS giro_propietario_ok,
                          i.aplazamientos AS intervencion_aplazamientos,
                          (p.intervencion_id IS NOT NULL AND EXISTS (
                              SELECT 1 FROM evento_intervencion ei
                               WHERE ei.usuario_id = :usuario
                                 AND ei.intervencion_id = p.intervencion_id
                                 AND ei.accion = 'POSTPONE'
                          )) AS intervencion_tiene_postpone
                     FROM resultado_pausa r
                     JOIN pausa p ON p.pausa_id = r.pausa_id
                     LEFT JOIN giro_ruleta g ON g.giro_ruleta_id = p.giro_ruleta_id
                     LEFT JOIN intervencion gi
                            ON gi.intervencion_id = g.intervencion_id
                           AND gi.usuario_id = :usuario
                     LEFT JOIN intervencion i
                            ON i.intervencion_id = p.intervencion_id
                           AND i.usuario_id = :usuario
                    WHERE p.usuario_id = :usuario
                      AND r.desenlace_pausa = 'COMPLETED'
                      AND r.actividad_cumplida
                      AND r.fecha_ocurrencia >= :desde
                      AND r.fecha_ocurrencia < :hasta
                    ORDER BY r.fecha_ocurrencia, r.resultado_pausa_id, p.pausa_id"""
            ),
            {"usuario": user_id, "desde": desde, "hasta": hasta},
        ).mappings().all()
        return [
            PausaCompletadaRegistrada(
                pause_id=fila["pausa_id"],
                result_id=fila["resultado_pausa_id"],
                occurred_at=fila["fecha_ocurrencia"],
                intervention_id=fila["intervencion_id"],
                origin=fila["origen"],
                pause_type=fila["tipo_pausa"],
                spin_id=fila["giro_ruleta_id"],
                spin_outcome=fila["giro_resultado"],
                spin_pause_type=fila["giro_tipo_pausa"],
                spin_accepted=fila["giro_aceptado"],
                spin_discarded=fila["giro_descartado"],
                spin_owner_ok=bool(fila["giro_propietario_ok"]),
                intervention_postponements=fila["intervencion_aplazamientos"],
                intervention_has_postpone_event=bool(fila["intervencion_tiene_postpone"]),
            )
            for fila in filas
        ]

    def intervenciones(
        self, user_id: uuid.UUID, desde: datetime, hasta: datetime,
    ) -> list[IntervencionRegistrada]:
        filas = self._session.execute(
            text(
                """SELECT i.intervencion_id, e.fecha_ocurrencia, i.estado_intervencion,
                          EXISTS (
                              SELECT 1 FROM evento_entrega ee
                               WHERE ee.intervencion_id = i.intervencion_id
                                 AND ee.desenlace_entrega = 'PRESENTED'
                          ) AS entrega_presentada,
                          EXISTS (
                              SELECT 1 FROM evento_entrega ee
                               WHERE ee.intervencion_id = i.intervencion_id
                                 AND ee.desenlace_entrega = 'FAILED'
                          ) AS entrega_fallida,
                          EXISTS (
                              SELECT 1 FROM evento_entrega ee
                               WHERE ee.intervencion_id = i.intervencion_id
                                 AND ee.desenlace_entrega = 'UNKNOWN'
                          ) AS entrega_incierta,
                          EXISTS (
                              SELECT 1 FROM evento_entrega ee
                               WHERE ee.intervencion_id = i.intervencion_id
                          ) AS tiene_entrega,
                          EXISTS (
                              SELECT 1 FROM evento_intervencion ei
                               WHERE ei.usuario_id = i.usuario_id
                                 AND ei.intervencion_id = i.intervencion_id
                          ) AS tiene_interaccion,
                          EXISTS (
                              SELECT 1 FROM pausa p
                               WHERE p.usuario_id = i.usuario_id
                                 AND p.intervencion_id = i.intervencion_id
                          ) AS tiene_pausa
                     FROM intervencion i
                     JOIN evento_uso e
                       ON e.usuario_id = i.usuario_id
                      AND e.evento_uso_id = i.evento_uso_id
                    WHERE i.usuario_id = :usuario
                      AND e.fecha_ocurrencia >= :desde
                      AND e.fecha_ocurrencia < :hasta
                    ORDER BY e.fecha_ocurrencia, i.intervencion_id"""
            ),
            {"usuario": user_id, "desde": desde, "hasta": hasta},
        ).mappings().all()
        return [
            IntervencionRegistrada(
                id=fila["intervencion_id"],
                occurred_at=fila["fecha_ocurrencia"],
                state=fila["estado_intervencion"],
                has_presented_delivery=bool(fila["entrega_presentada"]),
                has_failed_delivery=bool(fila["entrega_fallida"]),
                has_unknown_delivery=bool(fila["entrega_incierta"]),
                has_any_delivery=bool(fila["tiene_entrega"]),
                has_interaction_event=bool(fila["tiene_interaccion"]),
                has_any_pause=bool(fila["tiene_pausa"]),
            )
            for fila in filas
        ]

    def sesiones(
        self, user_id: uuid.UUID, desde: datetime, hasta: datetime,
    ) -> list[EventoUso]:
        return RepositorioSqlPromediosSemanales(self._session).sesiones(
            user_id, None, desde, hasta,
        )

    def coberturas(
        self, user_id: uuid.UUID, desde: datetime, hasta: datetime,
    ) -> list[CoverageEvent]:
        return RepositorioSqlPromediosSemanales(self._session).coberturas(
            user_id, None, desde, hasta,
        )

    def recompensas(
        self, user_id: uuid.UUID, week_start: date, week_end: date,
    ) -> dict[date, list[int]]:
        filas = self._session.execute(
            text(
                """SELECT dia_logico, minutos FROM recompensa
                    WHERE usuario_id = :usuario
                      AND dia_logico >= :desde AND dia_logico <= :hasta
                    ORDER BY dia_logico, recompensa_id"""
            ),
            {"usuario": user_id, "desde": week_start, "hasta": week_end},
        )
        resultado: dict[date, list[int]] = defaultdict(list)
        for dia, minutos in filas:
            resultado[dia].append(int(minutos))
        return dict(resultado)
