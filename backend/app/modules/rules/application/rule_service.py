import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from app.modules.rules.domain.entities import Rule, RuleValues
from app.modules.rules.domain.repositories import RuleRepository
from app.modules.rules.domain.rules import find_rule_problems
from app.shared.errors import ApiError
from app.shared.pagination import decode_cursor, encode_cursor


@dataclass(frozen=True)
class RulePage:
    rules: list[Rule]
    next_cursor: str | None


def _require_valid(values: RuleValues) -> None:
    problems = find_rule_problems(values)
    if problems:
        raise ApiError(422, "VALIDATION_ERROR", problems)


class RuleService:
    def __init__(self, rules: RuleRepository, commit: Callable[[], None]):
        self._rules = rules
        self._commit = commit

    def list_rules(
        self, user_id: uuid.UUID, enabled: bool | None, cursor: str | None, limit: int
    ) -> RulePage:
        after = decode_cursor(cursor) if cursor else None
        found = self._rules.find(user_id, enabled, after, limit + 1)
        page = found[:limit]
        has_more = len(found) > limit
        next_cursor = encode_cursor(page[-1].values.type, page[-1].id) if has_more else None
        return RulePage(page, next_cursor)

    def create(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, values: RuleValues
    ) -> tuple[Rule, bool]:
        """La regla y si se creó ahora; un reintento idéntico devuelve la original."""
        self._rules.lock_user(user_id)
        previous = self._find_previous(user_id, operation_id, values)
        if previous is not None:
            return previous, False

        _require_valid(values)
        rule = Rule(
            id=uuid.uuid4(),
            user_id=user_id,
            values=values,
            version=1,
            updated_at=datetime.now(timezone.utc),
        )
        self._rules.add(rule, operation_id)
        self._rules.incrementar_configuracion(user_id)
        self._commit()
        return self._rules.get(user_id, rule.id), True

    def update(
        self, user_id: uuid.UUID, rule_id: uuid.UUID, changes: dict, expected_version: int
    ) -> Rule:
        self._rules.lock_user(user_id)
        rule = self._rules.get(user_id, rule_id)
        if rule is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        if rule.version != expected_version:
            raise ApiError(412, "VERSION_CONFLICT")
        # Se valida el estado final: cambiar de tipo exige enviar en null los parámetros del anterior.
        values = replace(rule.values, **changes)
        _require_valid(values)
        if values == rule.values:
            return rule
        if not self._rules.replace(replace(rule, values=values), expected_version):
            raise ApiError(412, "VERSION_CONFLICT")
        self._rules.incrementar_configuracion(user_id)
        self._commit()
        return self._rules.get(user_id, rule_id)

    def delete(self, user_id: uuid.UUID, rule_id: uuid.UUID, expected_version: int) -> None:
        self._rules.lock_user(user_id)
        rule = self._rules.get(user_id, rule_id)
        if rule is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        if not self._rules.soft_delete(user_id, rule_id, expected_version):
            raise ApiError(412, "VERSION_CONFLICT")
        self._rules.incrementar_configuracion(user_id)
        self._commit()

    def _find_previous(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, values: RuleValues
    ) -> Rule | None:
        operacion = self._rules.buscar_creacion(user_id, operation_id, values)
        if operacion is None:
            return None
        rule_id, coincide = operacion
        if not coincide:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT")
        rule = self._rules.get(user_id, rule_id)
        if rule is None:
            # La regla se eliminó después de crearla: el reintento ya no puede recuperarla.
            raise ApiError(409, "INVALID_STATE")
        return rule
