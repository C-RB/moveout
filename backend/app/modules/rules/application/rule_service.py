import uuid
from dataclasses import dataclass

from app.modules.rules.domain.entities import Rule
from app.modules.rules.domain.repositories import RuleRepository
from app.shared.pagination import decode_cursor, encode_cursor


@dataclass(frozen=True)
class RulePage:
    rules: list[Rule]
    next_cursor: str | None


class RuleService:
    def __init__(self, rules: RuleRepository):
        self._rules = rules

    def list_rules(
        self, user_id: uuid.UUID, enabled: bool | None, cursor: str | None, limit: int
    ) -> RulePage:
        after = decode_cursor(cursor) if cursor else None
        found = self._rules.find(user_id, enabled, after, limit + 1)
        page = found[:limit]
        has_more = len(found) > limit
        next_cursor = encode_cursor(page[-1].values.type, page[-1].id) if has_more else None
        return RulePage(page, next_cursor)
