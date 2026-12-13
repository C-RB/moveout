import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from app.modules.privacy.domain.entities import PrivacyRequest, PrivacyRequestValues
from app.modules.privacy.domain.repositories import PrivacyRequestRepository
from app.shared.errors import ApiError


class PrivacyService:
    def __init__(self, requests: PrivacyRequestRepository, commit: Callable[[], None]):
        self._requests = requests
        self._commit = commit

    def create(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, values: PrivacyRequestValues
    ) -> PrivacyRequest:
        """La solicitud; un reintento con igual operation_id devuelve la original."""
        self._requests.lock_user(user_id)
        previous = self._find_previous(user_id, operation_id, values)
        if previous is not None:
            return previous

        request = PrivacyRequest(
            id=uuid.uuid4(),
            user_id=user_id,
            values=values,
            status="RECEIVED",
            requested_at=datetime.now(timezone.utc),
            completed_at=None,
            download_url=None,
            download_expires_at=None,
        )
        self._requests.add(request, operation_id)
        self._commit()
        return self._requests.get(user_id, request.id)

    def get(self, user_id: uuid.UUID, request_id: uuid.UUID) -> PrivacyRequest:
        request = self._requests.get(user_id, request_id)
        if request is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        return request

    def _find_previous(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, values: PrivacyRequestValues
    ) -> PrivacyRequest | None:
        previous = self._requests.get_by_operation(user_id, operation_id)
        # El mismo UUID usado en otro tipo de operación también es un conflicto.
        if previous is None and self._requests.operation_exists(user_id, operation_id):
            raise ApiError(409, "INVALID_STATE")
        if previous is not None and not previous.was_created_by(values):
            raise ApiError(409, "INVALID_STATE")
        return previous
