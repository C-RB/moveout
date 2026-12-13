import uuid
from datetime import datetime
from typing import Protocol

from app.modules.contexts.domain.entities import ActiveContext, Context, ContextEvent, StoredContextEvent


class ContextRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def find(
        self, user_id: uuid.UUID, after: tuple[str, uuid.UUID] | None, limit: int
    ) -> list[Context]:
        """Por nombre y luego id, para el cursor."""

    def get(self, user_id: uuid.UUID, context_id: uuid.UUID) -> Context | None: ...

    def get_by_operation(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> Context | None: ...

    def operation_exists(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> bool: ...

    def add(self, context: Context, operation_id: uuid.UUID) -> None: ...

    def replace(self, context: Context, expected_version: int) -> bool:
        """False si la versión ya cambió."""

    def delete(self, user_id: uuid.UUID, context_id: uuid.UUID, expected_version: int) -> bool:
        """False si la versión ya cambió o el recurso no es del usuario."""


class ActiveContextRepository(Protocol):
    def get(self, user_id: uuid.UUID) -> ActiveContext: ...

    def stored_event(self, user_id: uuid.UUID) -> StoredContextEvent | None: ...

    def upsert(self, user_id: uuid.UUID, event: ContextEvent, received_at: datetime) -> None: ...
