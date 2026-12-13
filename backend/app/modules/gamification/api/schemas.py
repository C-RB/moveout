import uuid
from datetime import datetime

from pydantic import BaseModel

from app.modules.gamification.domain.entities import Trophy
from app.shared.schemas import PaginationOut


class ProgressOut(BaseModel):
    current: int
    target: int


class TrophyOut(BaseModel):
    id: uuid.UUID
    name: str | None
    rarity: str
    secret: bool
    condition: str | None
    progress: ProgressOut | None
    unlocked: bool
    unlocked_at: datetime | None

    @classmethod
    def from_trophy(cls, trophy: Trophy) -> "TrophyOut":
        hidden = trophy.hidden
        return cls(
            id=trophy.id,
            name=None if hidden else trophy.name,
            rarity=trophy.rarity,
            secret=trophy.secret,
            condition=None if hidden else trophy.condition,
            progress=None if hidden else ProgressOut(current=trophy.current, target=trophy.target),
            unlocked=trophy.unlocked,
            unlocked_at=trophy.unlocked_at,
        )


class TrophyListOut(BaseModel):
    data: list[TrophyOut]
    pagination: PaginationOut
