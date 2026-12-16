import uuid
from datetime import datetime

from pydantic import BaseModel, model_serializer

from app.modules.rules.domain.entities import Rule
from app.shared.schemas import PaginationOut


class RuleOut(BaseModel):
    id: uuid.UUID
    type: str
    app_packages: list[str]
    enabled: bool
    max_minutes: int | None = None
    rest_minutes: int | None = None
    max_usage_minutes: int | None = None
    window_minutes: int | None = None
    version: int
    updated_at: datetime

    @model_serializer(mode="wrap")
    def omitir_parametros_de_otro_tipo(self, handler):
        # Como en el contrato: una LONG_SESSION no trae window_minutes, ni siquiera en null.
        return {campo: valor for campo, valor in handler(self).items() if valor is not None}

    @classmethod
    def from_rule(cls, rule: Rule) -> "RuleOut":
        values = rule.values
        return cls(
            id=rule.id,
            type=values.type,
            app_packages=values.app_packages,
            enabled=values.enabled,
            max_minutes=values.max_minutes,
            rest_minutes=values.rest_minutes,
            max_usage_minutes=values.max_usage_minutes,
            window_minutes=values.window_minutes,
            version=rule.version,
            updated_at=rule.updated_at,
        )


class RuleListOut(BaseModel):
    data: list[RuleOut]
    pagination: PaginationOut
