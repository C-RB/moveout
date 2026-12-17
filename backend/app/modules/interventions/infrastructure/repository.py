import uuid
from collections import defaultdict
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.interventions.domain.entities import Intervention, InterventionState, Reward, RewardDecision

from app.shared.errors import ApiError


DECISIONES = """
    SELECT d.intervencion_id, d.motivo, d.giro_ruleta_id, d.pausa_id, d.recompensa_id,
           r.origen_recompensa, r.dia_logico, r.minutos, r.fecha_otorgamiento,
           0 AS prioridad, d.fecha_decision AS fecha_orden, d.decision_recompensa_id AS id_orden
      FROM decision_recompensa d
      LEFT JOIN recompensa r ON r.recompensa_id = d.recompensa_id
"""


def decision_desde_fila(row) -> RewardDecision:
    reward = None
    if row["recompensa_id"] is not None:
        reward = Reward(
            id=row["recompensa_id"],
            source=row["origen_recompensa"],
            source_id=row["pausa_id"] or row["giro_ruleta_id"],
            logical_day=row["dia_logico"],
            minutes=row["minutos"],
            granted_at=row["fecha_otorgamiento"],
        )
    return RewardDecision(reason=row["motivo"], reward=reward)


class ConsultasIntervenciones:
    _INTERVENCIONES = """
        SELECT i.*, e.paquete_app
          FROM intervencion i
          JOIN evento_uso e USING (evento_uso_id, usuario_id)
         WHERE i.usuario_id = :usuario
    """

    def __init__(self, sesion: Session):
        self._sesion = sesion

    def obtener(self, usuario: uuid.UUID, identificador: uuid.UUID) -> Intervention | None:
        filas = self._sesion.execute(
            text(self._INTERVENCIONES + " AND i.intervencion_id = :id"),
            {"usuario": usuario, "id": identificador},
        ).mappings().all()
        return next(iter(self._completar(usuario, filas)), None)

    def contiene_posicion(self, usuario: uuid.UUID, posicion: tuple[datetime, uuid.UUID]) -> bool:
        fecha, identificador = posicion
        return self._sesion.scalar(
            text("""SELECT EXISTS (
                SELECT 1 FROM intervencion WHERE usuario_id = :usuario
                    AND intervencion_id = :id AND fecha_creacion = :fecha
            )"""),
            {"usuario": usuario, "id": identificador, "fecha": fecha},
        )

    def listar(
        self, usuario: uuid.UUID, desde: datetime, hasta: datetime, estado: InterventionState | None,
        posicion: tuple[datetime, uuid.UUID] | None, limite: int,
    ) -> tuple[list[Intervention], bool]:
        consulta = self._INTERVENCIONES + " AND i.fecha_creacion >= :desde AND i.fecha_creacion < :hasta"
        parametros = {"usuario": usuario, "desde": desde, "hasta": hasta, "limite": limite + 1}
        if estado is not None:
            consulta += " AND i.estado_intervencion = :estado"
            parametros["estado"] = estado
        if posicion is not None:
            consulta += " AND (i.fecha_creacion, i.intervencion_id) < (:fecha_cursor, :id_cursor)"
            parametros["fecha_cursor"], parametros["id_cursor"] = posicion
        filas = self._sesion.execute(
            text(consulta + " ORDER BY i.fecha_creacion DESC, i.intervencion_id DESC LIMIT :limite"),
            parametros,
        ).mappings().all()
        return self._completar(usuario, filas[:limite]), len(filas) > limite

    def _completar(self, usuario, filas) -> list[Intervention]:
        if not filas:
            return []
        parametros = {"usuario": usuario, "ids": [fila["intervencion_id"] for fila in filas]}
        reglas = defaultdict(list)
        for intervencion, regla in self._sesion.execute(
            text("""SELECT ir.intervencion_id, ir.regla_id FROM intervencion_regla ir
                      JOIN regla r USING (regla_id)
                     WHERE ir.intervencion_id = ANY(:ids) AND r.usuario_id = :usuario
                     ORDER BY ir.intervencion_id, ir.regla_id"""),
            parametros,
        ):
            reglas[intervencion].append(regla)

        if any(not (reglas.get(fila["intervencion_id"]) or fila["por_limite_diario"]) for fila in filas):
            raise ApiError(500, "INTERNAL_ERROR")

        decisiones = defaultdict(list)
        for fila in self._sesion.execute(
            text(DECISIONES + """
                LEFT JOIN giro_ruleta g ON g.giro_ruleta_id = d.giro_ruleta_id
                LEFT JOIN pausa p ON p.pausa_id = d.pausa_id
               WHERE d.usuario_id = :usuario AND d.intervencion_id = ANY(:ids)
                 AND (g.intervencion_id = d.intervencion_id OR
                     (p.intervencion_id = d.intervencion_id AND p.usuario_id = d.usuario_id))
                 AND (d.recompensa_id IS NULL OR
                     (r.usuario_id = d.usuario_id
                      AND r.pausa_id IS NOT DISTINCT FROM d.pausa_id
                      AND r.giro_ruleta_id IS NOT DISTINCT FROM d.giro_ruleta_id))
               UNION ALL
              SELECT i.intervencion_id, 'GRANTED',
                     r.giro_ruleta_id, r.pausa_id, r.recompensa_id,
                     r.origen_recompensa, r.dia_logico, r.minutos, r.fecha_otorgamiento,
                     1, r.fecha_otorgamiento, r.recompensa_id
                FROM recompensa r
                LEFT JOIN giro_ruleta g ON g.giro_ruleta_id = r.giro_ruleta_id
                     AND g.aceptado AND NOT g.descartado
                     AND g.tipo_resultado = 'TIME_PRIZE' AND g.minutos_premio = r.minutos
                LEFT JOIN pausa p ON p.pausa_id = r.pausa_id AND p.usuario_id = r.usuario_id
                     AND p.origen = 'INTERVENTION' AND p.estado_pausa = 'COMPLETED' AND r.minutos = 5
                JOIN intervencion i ON i.intervencion_id = COALESCE(g.intervencion_id, p.intervencion_id)
                     AND i.usuario_id = r.usuario_id
               WHERE r.usuario_id = :usuario
                 AND i.intervencion_id = ANY(:ids)
                 AND NOT EXISTS (
                     SELECT 1
                       FROM decision_recompensa existente
                      WHERE existente.usuario_id = r.usuario_id
                        AND existente.intervencion_id = i.intervencion_id
                        AND (existente.giro_ruleta_id = r.giro_ruleta_id
                             OR existente.pausa_id = r.pausa_id)
                        AND (existente.recompensa_id IS NULL OR existente.recompensa_id = r.recompensa_id)
                 )
               ORDER BY prioridad, fecha_orden, id_orden
            """),
            parametros,
        ).mappings():
            decisiones[fila["intervencion_id"]].append(decision_desde_fila(fila))

        return [
            Intervention(
                id=fila["intervencion_id"],
                usage_event_id=fila["evento_uso_id"],
                app_package=fila["paquete_app"],
                matched_rule_ids=reglas[fila["intervencion_id"]],
                daily_limit_triggered=fila["por_limite_diario"],
                requested_level=fila["nivel_solicitado"],
                applied_level=fila["nivel_aplicado"],
                state=fila["estado_intervencion"],
                postponements=fila["aplazamientos"],
                resume_at=fila["reanudar_en"],
                limited_until=fila["limitada_hasta"],
                created_at=fila["fecha_creacion"],
                reward_decisions=decisiones[fila["intervencion_id"]],
            )
            for fila in filas
        ]
