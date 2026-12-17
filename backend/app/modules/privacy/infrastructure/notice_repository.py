from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.privacy.domain.entities import Purpose, Terms


class SqlNoticeRepository:
    def __init__(self, session: Session):
        self._session = session

    def terminos(self) -> Terms | None:
        fila = self._session.execute(
            text(
                "SELECT version_terminos, texto FROM version_terminos "
                "ORDER BY fecha_publicacion DESC, version_terminos DESC LIMIT 1"
            )
        ).mappings().first()
        if fila is None:
            return None
        return Terms(version=fila["version_terminos"], text=fila["texto"])

    def finalidades(self) -> list[Purpose]:
        filas = self._session.execute(
            text(
                """
                WITH ultimas AS (
                    SELECT DISTINCT ON (codigo_finalidad)
                           codigo_finalidad, version_texto, texto, duracion, divulgacion_terceros
                    FROM finalidad_version
                    ORDER BY codigo_finalidad, fecha_publicacion DESC, version_texto DESC
                )
                SELECT u.codigo_finalidad, f.opcional, u.version_texto, u.texto,
                       u.duracion, u.divulgacion_terceros,
                       COALESCE(array_agg(t.tipo_dato ORDER BY t.tipo_dato)
                                FILTER (WHERE t.tipo_dato IS NOT NULL), '{}') AS data_types
                FROM ultimas u
                JOIN finalidad f ON f.codigo_finalidad = u.codigo_finalidad
                LEFT JOIN finalidad_version_tipo_dato t
                       ON t.codigo_finalidad = u.codigo_finalidad
                      AND t.version_texto = u.version_texto
                GROUP BY u.codigo_finalidad, f.opcional, u.version_texto, u.texto,
                         u.duracion, u.divulgacion_terceros
                ORDER BY u.codigo_finalidad
                """
            )
        ).mappings()
        return [
            Purpose(
                code=fila["codigo_finalidad"],
                version=fila["version_texto"],
                text=fila["texto"],
                optional=fila["opcional"],
                data_types=list(fila["data_types"]),
                duration=fila["duracion"],
                third_party_disclosure=fila["divulgacion_terceros"],
            )
            for fila in filas
        ]
