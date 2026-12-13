from collections.abc import Callable

from app.modules.usage.domain.entities import CoverageEvent
from app.modules.usage.domain.repositories import CoverageRepository
from app.shared.acknowledgement import Acknowledgement
from app.shared.errors import ApiError


class CoverageService:
    def __init__(self, coverage: CoverageRepository, commit: Callable[[], None]):
        self._coverage = coverage
        self._commit = commit

    def register(self, event: CoverageEvent) -> Acknowledgement:
        received_at = self._coverage.add(event)
        if received_at is None:
            return self._acknowledge_retry(event)
        self._commit()
        return Acknowledgement(event.event_id, "ACCEPTED", received_at)

    def _acknowledge_retry(self, event: CoverageEvent) -> Acknowledgement:
        original = self._coverage.get(event.event_id)
        # También cubre el UUID de otra persona, sin revelar su evento.
        if original.event != event:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT")
        return Acknowledgement(event.event_id, "DUPLICATE", original.received_at)
