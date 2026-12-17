import uuid
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session


class SqlDailyProgress:
    def __init__(self, session: Session):
        self._session = session

    def reward_minutes(self, user_id: uuid.UUID, logical_day: date) -> list[int]:
        # recompensa solo guarda concesiones confirmadas: las candidatas offline no llegan a la tabla.
        return list(
            self._session.scalars(
                text("SELECT minutos FROM recompensa WHERE usuario_id = :usuario AND dia_logico = :dia"),
                {"usuario": user_id, "dia": logical_day},
            )
        )

    def current_streak(self, user_id: uuid.UUID) -> int:
        racha = self._session.scalar(
            text("SELECT racha_actual FROM racha_usuario WHERE usuario_id = :usuario"), {"usuario": user_id}
        )
        return racha or 0
