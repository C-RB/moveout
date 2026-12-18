from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.gamification.domain.entities import (
    EvidenciaRecepcion,
    IntervencionDetectada,
)


class SqlProgressRepository:
    def __init__(self, session: Session):
        self._session = session

    def fecha_alta(self, user_id: uuid.UUID) -> datetime | None:
        return self._session.scalar(
            text("SELECT fecha_registro FROM usuario WHERE usuario_id = :usuario"),
            {"usuario": user_id},
        )

    def intervenciones_detectadas(
        self, user_id: uuid.UUID, desde: datetime, hasta: datetime,
    ) -> list[IntervencionDetectada]:
        filas = self._session.execute(
            text(
                """SELECT i.intervencion_id, e.fecha_ocurrencia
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
            IntervencionDetectada(id=fila["intervencion_id"], occurred_at=fila["fecha_ocurrencia"])
            for fila in filas
        ]

    def evidencias_recepcion(
        self, user_id: uuid.UUID, desde: datetime, hasta: datetime,
    ) -> list[EvidenciaRecepcion]:
        filas = self._session.execute(
            text(
                """SELECT intervencion_id, fecha_ocurrencia, tipo
                     FROM (
                       SELECT ee.intervencion_id, ee.fecha_ocurrencia,
                              CASE ee.desenlace_entrega
                                WHEN 'PRESENTED' THEN 'POSITIVA'
                                WHEN 'FAILED' THEN 'FALLIDA'
                                ELSE 'INCIERTA'
                              END AS tipo
                         FROM evento_entrega ee
                         JOIN intervencion i
                           ON i.intervencion_id = ee.intervencion_id
                          AND i.usuario_id = :usuario
                        WHERE ee.fecha_ocurrencia >= :desde
                          AND ee.fecha_ocurrencia < :hasta
                       UNION ALL
                       SELECT ei.intervencion_id, ei.fecha_ocurrencia, 'POSITIVA'
                         FROM evento_intervencion ei
                        WHERE ei.usuario_id = :usuario
                          AND ei.fecha_ocurrencia >= :desde
                          AND ei.fecha_ocurrencia < :hasta
                       UNION ALL
                       SELECT p.intervencion_id, p.fecha_inicio, 'POSITIVA'
                         FROM pausa p
                        WHERE p.usuario_id = :usuario
                          AND p.intervencion_id IS NOT NULL
                          AND p.fecha_inicio >= :desde
                          AND p.fecha_inicio < :hasta
                     ) evidencia
                    ORDER BY fecha_ocurrencia, intervencion_id, tipo"""
            ),
            {"usuario": user_id, "desde": desde, "hasta": hasta},
        ).mappings().all()
        return [
            EvidenciaRecepcion(
                intervencion_id=fila["intervencion_id"],
                occurred_at=fila["fecha_ocurrencia"],
                tipo=fila["tipo"],
            )
            for fila in filas
        ]

    def guardar_racha(
        self,
        user_id: uuid.UUID,
        *,
        racha_actual: int,
        mejor_racha: int,
        perdon_disponible: bool,
        dias_cumplidos_desde_perdon: int,
        actualizado_en: datetime,
    ) -> None:
        self._session.execute(
            text(
                """INSERT INTO racha_usuario
                       (usuario_id, racha_actual, mejor_racha, perdon_disponible,
                        dias_cumplidos_desde_perdon, fecha_actualizacion)
                   VALUES (:usuario, :actual, :mejor, :perdon, :dias, :instante)
                   ON CONFLICT (usuario_id) DO UPDATE
                      SET racha_actual = EXCLUDED.racha_actual,
                          mejor_racha = EXCLUDED.mejor_racha,
                          perdon_disponible = EXCLUDED.perdon_disponible,
                          dias_cumplidos_desde_perdon =
                            EXCLUDED.dias_cumplidos_desde_perdon,
                          fecha_actualizacion = EXCLUDED.fecha_actualizacion"""
            ),
            {
                "usuario": user_id,
                "actual": racha_actual,
                "mejor": mejor_racha,
                "perdon": perdon_disponible,
                "dias": dias_cumplidos_desde_perdon,
                "instante": actualizado_en,
            },
        )
