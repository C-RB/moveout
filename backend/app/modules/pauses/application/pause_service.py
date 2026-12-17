import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime

from app.modules.pauses.application.exercise_selector import ExerciseSelector, Selection
from app.modules.pauses.domain.entities import FrozenConfiguration, GiroDePausa, Pause, PauseRequest
from app.modules.pauses.domain.repositories import InterventionReader, LectorGiros, PauseRepository
from app.shared.errors import ApiError
from app.shared.pagination import decode_cursor, encode_cursor


@dataclass(frozen=True)
class PausePage:
    pauses: list[Pause]
    next_cursor: str | None


def _decode_position(cursor: str) -> tuple[datetime, uuid.UUID]:
    started_at, pause_id = decode_cursor(cursor)
    try:
        return datetime.fromisoformat(started_at), pause_id
    except ValueError:
        raise ApiError(400, "INVALID_CURSOR")


class PauseService:
    def __init__(
        self,
        pauses: PauseRepository,
        interventions: InterventionReader,
        selector: ExerciseSelector,
        giros: LectorGiros,
        commit: Callable[[], None],
    ):
        self._pauses = pauses
        self._interventions = interventions
        self._selector = selector
        self._giros = giros
        self._commit = commit

    def start(self, request: PauseRequest) -> tuple[Pause, bool]:
        """La pausa y si se creó ahora; un reintento devuelve la original."""
        self._pauses.lock_user(request.user_id)
        previous = self._find_previous(request)
        if previous is not None:
            return previous, False

        request, multiplier = self._resolve_spin(request)
        self._require_accepted_intervention(request)
        pause = self._build(request, self._selector.select(request, multiplier))
        self._pauses.add(pause, request.operation_id)
        self._commit()
        return pause, True

    def get(self, user_id: uuid.UUID, pause_id: uuid.UUID) -> Pause:
        pause = self._pauses.get(user_id, pause_id)
        if pause is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        return pause

    def list_pauses(
        self,
        user_id: uuid.UUID,
        started_from: datetime,
        started_before: datetime,
        state: str | None,
        cursor: str | None,
        limit: int,
    ) -> PausePage:
        if started_before <= started_from:
            raise ApiError(422, "VALIDATION_ERROR", [{"field": "to", "issue": "must_be_after_from"}])
        after = _decode_position(cursor) if cursor else None
        found = self._pauses.find(user_id, started_from, started_before, state, after, limit + 1)
        page = found[:limit]
        has_more = len(found) > limit
        next_cursor = encode_cursor(page[-1].started_at.isoformat(), page[-1].id) if has_more else None
        return PausePage(page, next_cursor)

    def _find_previous(self, request: PauseRequest) -> Pause | None:
        by_operation = self._pauses.get_by_operation(request.user_id, request.operation_id)
        # El mismo UUID usado en otro tipo de operación también es un conflicto.
        if by_operation is None and self._pauses.operation_exists(request.user_id, request.operation_id):
            raise ApiError(409, "IDEMPOTENCY_CONFLICT")
        previous = by_operation or self._pauses.get_by_local_id(request.user_id, request.local_pause_id)
        if previous is not None and not previous.was_created_by(request):
            raise ApiError(409, "IDEMPOTENCY_CONFLICT")
        return previous

    def _resolve_spin(self, request: PauseRequest) -> tuple[PauseRequest, int]:
        """El tipo de pausa y el multiplicador salen del giro, nunca del cliente."""
        if request.spin_id is None:
            return request, 1
        spin = self._giros.buscar(request.user_id, request.spin_id)
        if spin is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        if not spin.sirve_para_pausa() or spin.intervention_id != request.intervention_id:
            raise ApiError(409, "INVALID_STATE")
        return replace(request, pause_type=spin.pause_type), spin.multiplier

    def _require_accepted_intervention(self, request: PauseRequest) -> None:
        if request.intervention_id is None:
            return
        state = self._interventions.state_of(request.user_id, request.intervention_id)
        if state != "PAUSE_ACCEPTED":
            raise ApiError(409, "INVALID_STATE")

    def _build(self, request: PauseRequest, selection: Selection) -> Pause:
        configuration = selection.configuration
        return Pause(
            id=uuid.uuid4(),
            user_id=request.user_id,
            local_pause_id=request.local_pause_id,
            intervention_id=request.intervention_id,
            origin="INTERVENTION" if request.intervention_id else "MANUAL",
            context_id=request.context_id,
            exercise_id=selection.exercise.id,
            spin_id=request.spin_id,
            pause_type=selection.pause_type,
            verification_method=request.verification_method,
            config_version=request.config_version,
            state="STARTED",
            started_at=request.occurred_at,
            configuration=FrozenConfiguration(
                sets=configuration.sets,
                repetitions=configuration.repetitions,
                active_seconds=configuration.active_seconds,
                rest_seconds=configuration.rest_seconds,
                estimated_duration_seconds=configuration.estimated_duration_seconds,
            ),
        )
