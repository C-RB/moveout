import uuid
from typing import Protocol

from app.modules.gamification.domain.entities import Trophy


class TrophyRepository(Protocol):
    def find(
        self, user_id: uuid.UUID, unlocked: bool | None, after_id: uuid.UUID | None, limit: int
    ) -> list[Trophy]: ...
