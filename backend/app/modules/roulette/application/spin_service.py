import secrets
import uuid
from collections.abc import Callable
from datetime import datetime, timezone

from app.modules.roulette.domain.draw import DRAW_SIZE, MAX_SPINS, draw
from app.modules.roulette.domain.entities import Spin
from app.modules.roulette.domain.repositories import SpinRepository
from app.shared.acknowledgement import Acknowledgement
from app.shared.errors import ApiError

# Solo se gira mientras la intervención sigue abierta: aceptada, completada o cerrada ya no.
SPINNABLE_STATES = {"PENDING", "POSTPONED"}


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SpinService:
    def __init__(
        self,
        spins: SpinRepository,
        commit: Callable[[], None],
        now: Callable[[], datetime] = utc_now,
    ):
        self._spins = spins
        self._commit = commit
        self._now = now

    def spin(
        self, user_id: uuid.UUID, intervention_id: uuid.UUID, event_id: uuid.UUID, occurred_at: datetime
    ) -> tuple[Spin, Acknowledgement]:
        # El bloqueo hace atómicos el conteo y el índice: dos giros simultáneos no comparten índice.
        self._spins.lock_user(user_id)

        # Un reintento devuelve el giro original aunque ya no queden giros o la intervención se haya cerrado.
        previous = self._spins.find_previous(user_id, event_id, intervention_id, occurred_at)
        if previous is not None:
            if not previous.same_request:
                raise ApiError(409, "IDEMPOTENCY_CONFLICT")
            return self._spins.get(previous.spin_id), Acknowledgement(event_id, "DUPLICATE", previous.received_at)

        state = self._spins.intervention_state(user_id, intervention_id)
        if state is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        if state not in SPINNABLE_STATES:
            raise ApiError(409, "INVALID_STATE")
        index = self._spins.count(intervention_id) + 1
        if index > MAX_SPINS:
            raise ApiError(409, "SPIN_LIMIT_REACHED")

        self._spins.discard_pending(intervention_id)
        validated_at = self._now()
        spin = Spin(
            id=uuid.uuid4(),
            intervention_id=intervention_id,
            # secrets.randbelow es uniforme: no hay sesgo de módulo ni de redondeo.
            draw=draw(index, secrets.randbelow(DRAW_SIZE)),
            occurred_at=occurred_at,
            validated_at=validated_at,
            accepted=False,
            discarded=False,
        )
        self._spins.add(spin, user_id, event_id)
        self._commit()
        return spin, Acknowledgement(event_id, "ACCEPTED", validated_at)
