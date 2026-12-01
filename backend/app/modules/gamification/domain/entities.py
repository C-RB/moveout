import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Trophy:

    id: uuid.UUID
    name: str
    rarity: str
    secret: bool
    condition: str
    target: int
    current: int
    unlocked_at: datetime | None

    @property
    def unlocked(self) -> bool:
        return self.unlocked_at is not None

    @property
    def hidden(self) -> bool:
        return self.secret and not self.unlocked
