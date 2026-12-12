import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from app.modules.contexts.domain.entities import ActiveContext, Context, ContextEvent, ContextValues
from app.modules.contexts.domain.repositories import ActiveContextRepository, ContextRepository
from app.modules.contexts.domain.rules import find_context_problems
from app.shared.acknowledgement import Acknowledgement
from app.shared.errors import ApiError
from app.shared.pagination import decode_cursor, encode_cursor


@dataclass(frozen=True)
class ContextPage:
    contexts: list[Context]
    next_cursor: str | None


class ContextService:
    def __init__(
        self,
        contexts: ContextRepository,
        active: ActiveContextRepository,
        commit: Callable[[], None],
    ):
        self._contexts = contexts
        self._active = active
        self._commit = commit

    def list_contexts(
        self, user_id: uuid.UUID, cursor: str | None, limit: int
    ) -> ContextPage:
        after = decode_cursor(cursor) if cursor else None
        found = self._contexts.find(user_id, after, limit + 1)
        page = found[:limit]
        has_more = len(found) > limit
        next_cursor = encode_cursor(page[-1].values.name, page[-1].id) if has_more else None
        return ContextPage(page, next_cursor)

    def create(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, values: ContextValues
    ) -> tuple[Context, bool]:
        """El contexto y si se creó ahora; un reintento devuelve el original."""
        self._contexts.lock_user(user_id)
        previous = self._find_previous(user_id, operation_id, values)
        if previous is not None:
            return previous, False

        self._require_valid(values)
        context = Context(
            id=uuid.uuid4(),
            user_id=user_id,
            values=values,
            version=1,
            updated_at=datetime.now(timezone.utc),
        )
        self._contexts.add(context, operation_id)
        self._commit()
        return self._contexts.get(user_id, context.id), True

    def update(
        self,
        user_id: uuid.UUID,
        context_id: uuid.UUID,
        changes: dict,
        expected_version: int,
    ) -> Context:
        # El contrato no distingue "no existe" de "versión vieja" en PATCH: ambos son 412.
        context = self._contexts.get(user_id, context_id)
        if context is None:
            raise ApiError(412, "VERSION_CONFLICT")
        values = replace(context.values, **changes)
        self._require_valid(values)
        updated = replace(context, values=values)
        if not self._contexts.replace(updated, expected_version):
            raise ApiError(412, "VERSION_CONFLICT")
        self._commit()
        return self._contexts.get(user_id, context_id)

    def delete(self, user_id: uuid.UUID, context_id: uuid.UUID, expected_version: int) -> None:
        if not self._contexts.delete(user_id, context_id, expected_version):
            raise ApiError(412, "VERSION_CONFLICT")
        self._commit()

    def active_context(self, user_id: uuid.UUID) -> ActiveContext:
        return self._active.get(user_id)

    def register_event(self, event: ContextEvent) -> Acknowledgement:
        self._contexts.lock_user(event.user_id)
        self._require_valid_event(event)

        stored = self._active.stored_event(event.user_id)
        if stored is not None and stored.event_id == event.event_id:
            if (
                stored.context_id == event.context_id
                and stored.source == event.source
                and stored.occurred_at == event.occurred_at
            ):
                return Acknowledgement(event.event_id, "DUPLICATE", stored.received_at)
            raise ApiError(409, "INVALID_STATE")

        received_at = datetime.now(timezone.utc)
        if stored is None or event.occurred_at >= stored.occurred_at:
            self._active.upsert(event.user_id, event, received_at)
        # Un evento atrasado se acepta sin reemplazar la selección posterior.
        self._commit()
        return Acknowledgement(event.event_id, "ACCEPTED", received_at)

    def _find_previous(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, values: ContextValues
    ) -> Context | None:
        previous = self._contexts.get_by_operation(user_id, operation_id)
        # El mismo UUID usado en otro tipo de operación también es un conflicto.
        if previous is None and self._contexts.operation_exists(user_id, operation_id):
            raise ApiError(409, "INVALID_STATE")
        if previous is not None and not previous.was_created_by(values):
            raise ApiError(409, "INVALID_STATE")
        return previous

    def _require_valid(self, values: ContextValues) -> None:
        problems = find_context_problems(values)
        if problems:
            raise ApiError(422, "VALIDATION_ERROR", problems)

    def _require_valid_event(self, event: ContextEvent) -> None:
        context = None
        if event.context_id is not None:
            context = self._contexts.get(event.user_id, event.context_id)
            if context is None:
                raise ApiError(422, "VALIDATION_ERROR", [{"field": "context_id", "issue": "unknown"}])
        if event.source == "LOCATION":
            if context is None:
                raise ApiError(422, "VALIDATION_ERROR", [{"field": "context_id", "issue": "required"}])
            if not context.values.auto_activation:
                raise ApiError(409, "INVALID_STATE")
