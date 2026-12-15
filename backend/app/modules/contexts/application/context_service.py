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


def _verificar_identidad(coincide: bool | None) -> None:
    if coincide is None:
        raise ApiError(409, "INVALID_STATE")
    if not coincide:
        raise ApiError(409, "IDEMPOTENCY_CONFLICT")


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
        ubicacion = values.location
        normalizada = ubicacion.normalizada() if ubicacion is not None else None
        valores_normalizados = replace(values, location=normalizada)
        self._contexts.lock_user(user_id)
        previous = self._find_previous(
            user_id, operation_id, valores_normalizados, coordenadas_exactas=ubicacion == normalizada
        )
        if previous is not None:
            return previous, False

        self._require_valid(user_id, valores_normalizados)
        context = Context(
            id=uuid.uuid4(),
            user_id=user_id,
            values=valores_normalizados,
            version=1,
            updated_at=datetime.now(timezone.utc),
        )
        self._contexts.add(context, operation_id)
        self._contexts.incrementar_configuracion(user_id)
        self._commit()
        return self._contexts.get(user_id, context.id), True

    def update(
        self,
        user_id: uuid.UUID,
        context_id: uuid.UUID,
        changes: dict,
        expected_version: int,
    ) -> Context:
        self._contexts.lock_user(user_id)
        # El contrato no distingue "no existe" de "versión vieja" en PATCH: ambos son 412.
        context = self._contexts.get(user_id, context_id)
        if context is None or context.version != expected_version:
            raise ApiError(412, "VERSION_CONFLICT")
        values = replace(context.values, **changes)
        self._require_valid(user_id, values)
        if values == context.values:
            return context
        updated = replace(context, values=values)
        if not self._contexts.replace(updated, expected_version):
            raise ApiError(412, "VERSION_CONFLICT")
        self._contexts.incrementar_configuracion(user_id)
        self._commit()
        return self._contexts.get(user_id, context_id)

    def delete(self, user_id: uuid.UUID, context_id: uuid.UUID, expected_version: int) -> None:
        self._contexts.lock_user(user_id)
        if not self._contexts.delete(user_id, context_id, expected_version):
            raise ApiError(412, "VERSION_CONFLICT")
        self._contexts.incrementar_configuracion(user_id)
        self._commit()

    def active_context(self, user_id: uuid.UUID) -> ActiveContext:
        return self._active.get(user_id)

    def register_event(self, event: ContextEvent) -> Acknowledgement:
        self._contexts.lock_user(event.user_id)
        received_at, nuevo, coincide = self._active.registrar_acuse(event)
        _verificar_identidad(coincide)
        if not nuevo:
            return Acknowledgement(event.event_id, "DUPLICATE", received_at)
        if event.occurred_at > received_at:
            raise ApiError(422, "VALIDATION_ERROR", [{"field": "occurred_at", "issue": "future"}])
        self._require_valid_event(event)
        actual = self._active.get(event.user_id)
        posterior = (
            actual.occurred_at is None
            or actual.occurred_at > received_at
            or event.occurred_at >= actual.occurred_at
        )
        if posterior and actual != ActiveContext(event.context_id, event.source, event.occurred_at):
            self._active.upsert(event.user_id, event, received_at)
            self._contexts.incrementar_configuracion(event.user_id)
        self._commit()
        return Acknowledgement(event.event_id, "ACCEPTED", received_at)

    def _find_previous(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, values: ContextValues, *,
        coordenadas_exactas: bool,
    ) -> Context | None:
        operacion = self._contexts.buscar_creacion(
            user_id, operation_id, values, coordenadas_exactas=coordenadas_exactas
        )
        if operacion is None:
            return None
        contexto_id, coincide = operacion
        _verificar_identidad(coincide)
        contexto = self._contexts.get(user_id, contexto_id)
        if contexto is None:
            raise ApiError(409, "INVALID_STATE")
        return contexto

    def _require_valid(self, user_id: uuid.UUID, values: ContextValues) -> None:
        problems = find_context_problems(values)
        if problems:
            raise ApiError(422, "VALIDATION_ERROR", problems)
        if values.auto_activation and not self._contexts.ubicacion_permitida(user_id):
            raise ApiError(422, "VALIDATION_ERROR", [
                {"field": "auto_activation", "issue": "location_consent_required"}
            ])

    def _require_valid_event(self, event: ContextEvent) -> None:
        context = None
        if event.context_id is not None:
            context = self._contexts.get(event.user_id, event.context_id)
            if context is None:
                raise ApiError(422, "VALIDATION_ERROR", [{"field": "context_id", "issue": "unknown"}])
        if event.source == "LOCATION":
            if context is None:
                raise ApiError(422, "VALIDATION_ERROR", [{"field": "context_id", "issue": "required"}])
            if not context.values.auto_activation or not self._contexts.ubicacion_permitida(
                event.user_id, event.occurred_at
            ):
                raise ApiError(409, "INVALID_STATE")
