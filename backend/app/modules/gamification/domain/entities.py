import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Trophy:
    """Un trofeo con el avance de un usuario."""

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
        """Un secreto bloqueado no revela su nombre, condición ni avance."""
        return self.secret and not self.unlocked
