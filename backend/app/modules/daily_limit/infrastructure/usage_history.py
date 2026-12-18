import uuid
from datetime import datetime

from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.modules.daily_limit.domain.suggestion import CoverageSample, UsageSample


class SqlUsageHistory:
    """Lee evento_uso y evento_cobertura. Cuando usage exponga #27 conviene leer de ahí."""

    def __init__(self, session: Session):
        self._session = session

    def usage(
        self, user_id: uuid.UUID, app_packages: list[str], starts_at: datetime, ends_at: datetime
    ) -> list[UsageSample]:
        if not app_packages:
            return []  # sin límite guardado aún no hay apps que medir
        rows = self._session.execute(
            text(
                """SELECT fecha_ocurrencia, segundos_uso FROM evento_uso
                    WHERE usuario_id = :usuario AND paquete_app IN :apps
                      AND fecha_ocurrencia >= :desde AND fecha_ocurrencia < :hasta"""
            ).bindparams(bindparam("apps", expanding=True)),
            {"usuario": user_id, "apps": app_packages, "desde": starts_at, "hasta": ends_at},
        )
        return [UsageSample(occurred_at=row[0], seconds=int(row[1])) for row in rows]

    def coverage(
        self, user_id: uuid.UUID, app_packages: list[str], starts_at: datetime, ends_at: datetime
    ) -> list[CoverageSample]:
        rows = self._session.execute(
            text(
                """SELECT inicio_intervalo, fin_intervalo, estado_monitoreo FROM evento_cobertura
                    WHERE usuario_id = :usuario AND paquete_app IN :apps
                      AND inicio_intervalo < :hasta AND fin_intervalo > :desde"""
            ).bindparams(bindparam("apps", expanding=True)),
            {"usuario": user_id, "apps": app_packages, "desde": starts_at, "hasta": ends_at},
        )
        return [CoverageSample(starts_at=row[0], ends_at=row[1], available=row[2] == "AVAILABLE") for row in rows]
