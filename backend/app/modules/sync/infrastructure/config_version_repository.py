import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

# Igual que el DEFAULT de version_configuracion_usuario: la primera revisión es 1.
INITIAL_VERSION = 1


class SqlConfigVersionRepository:
    def __init__(self, session: Session):
        self._session = session

    def current(self, user_id: uuid.UUID) -> int:
        version = self._session.scalar(
            text("SELECT version_configuracion FROM version_configuracion_usuario WHERE usuario_id = :usuario"),
            {"usuario": user_id},
        )
        return version or INITIAL_VERSION
