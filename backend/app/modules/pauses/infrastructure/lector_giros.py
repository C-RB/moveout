import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.pauses.domain.entities import GiroDePausa


class LectorSqlGiros:
    def __init__(self, sesion: Session):
        self._sesion = sesion

    def buscar(self, user_id: uuid.UUID, spin_id: uuid.UUID) -> GiroDePausa | None:
        fila = self._sesion.execute(
            text(
                """SELECT g.giro_ruleta_id, g.intervencion_id, g.tipo_resultado, g.tipo_pausa, g.multiplicador,
                          g.aceptado, g.descartado,
                          EXISTS (SELECT 1 FROM pausa p WHERE p.giro_ruleta_id = g.giro_ruleta_id) AS usado
                     FROM giro_ruleta g
                     JOIN intervencion i ON i.intervencion_id = g.intervencion_id
                    WHERE g.giro_ruleta_id = :giro AND i.usuario_id = :usuario"""
            ),
            {"giro": spin_id, "usuario": user_id},
        ).mappings().first()
        if fila is None:
            return None
        return GiroDePausa(
            id=fila["giro_ruleta_id"],
            intervention_id=fila["intervencion_id"],
            outcome=fila["tipo_resultado"],
            pause_type=fila["tipo_pausa"],
            multiplier=fila["multiplicador"],
            accepted=fila["aceptado"],
            discarded=fila["descartado"],
            used=fila["usado"],
        )
