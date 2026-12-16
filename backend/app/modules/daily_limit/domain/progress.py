import uuid
from datetime import date
from typing import Protocol


class DailyProgress(Protocol):
    def reward_minutes(self, user_id: uuid.UUID, logical_day: date) -> list[int]:
        """Minutos de cada recompensa otorgada por el backend en ese día lógico."""

    def current_streak(self, user_id: uuid.UUID) -> int:
        """Días cumplidos seguidos (racha actual); 0 si aún no hay racha."""
