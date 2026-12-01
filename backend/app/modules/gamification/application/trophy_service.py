import uuid
from dataclasses import dataclass

from app.modules.gamification.domain.entities import Trophy
from app.modules.gamification.domain.repositories import TrophyRepository
from app.shared.pagination import decode_cursor, encode_cursor


@dataclass(frozen=True)
class TrophyPage:
    trophies: list[Trophy]
    next_cursor: str | None


class TrophyService:
    def __init__(self, trophies: TrophyRepository):
        self._trophies = trophies

    def list_trophies(
        self, user_id: uuid.UUID, unlocked: bool | None, cursor: str | None, limit: int
    ) -> TrophyPage:
        after_id = decode_cursor(cursor)[1] if cursor else None
        found = self._trophies.find(user_id, unlocked, after_id, limit + 1)
        page = found[:limit]
        # El cursor lleva solo el id: con el nombre se filtraría el de un trofeo secreto.
        next_cursor = encode_cursor("", page[-1].id) if len(found) > limit else None
        return TrophyPage(page, next_cursor)
