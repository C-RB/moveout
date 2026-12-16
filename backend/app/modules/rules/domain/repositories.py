import uuid
from typing import Protocol

from app.modules.rules.domain.entities import Rule


class RuleRepository(Protocol):
    def find(
        self,
        user_id: uuid.UUID,
        enabled: bool | None,
        after: tuple[str, uuid.UUID] | None,
        limit: int,
    ) -> list[Rule]:
        """Reglas no eliminadas, por tipo y luego id, para el cursor."""
