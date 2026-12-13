import uuid
from typing import Protocol

from app.modules.privacy.domain.entities import PrivacyRequest


class PrivacyRequestRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def get(self, user_id: uuid.UUID, request_id: uuid.UUID) -> PrivacyRequest | None: ...

    def get_by_operation(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> PrivacyRequest | None: ...

    def operation_exists(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> bool: ...

    def add(self, request: PrivacyRequest, operation_id: uuid.UUID) -> None: ...
