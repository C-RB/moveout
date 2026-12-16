import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    model_serializer,
    model_validator,
)

from app.modules.rules.domain.entities import Rule, RuleValues
from app.shared.schemas import PaginationOut

MAX_PACKAGE_LENGTH = 255
# Las columnas son smallint: un valor mayor fallaría en la base con un 500.
MAX_MINUTES = 32767

PackageName = Annotated[StrictStr, Field(pattern=r"^[A-Za-z0-9_.]+$", max_length=MAX_PACKAGE_LENGTH)]
Minutes = Annotated[StrictInt, Field(le=MAX_MINUTES)]


class RuleInput(BaseModel):
    """Cuerpo de POST. Los mínimos y la compatibilidad por tipo los valida el dominio."""

    model_config = ConfigDict(extra="forbid")

    operation_id: uuid.UUID
    type: Literal["LONG_SESSION", "FREQUENT_USE"]
    app_packages: list[PackageName]
    enabled: StrictBool
    max_minutes: Minutes | None = None
    rest_minutes: Minutes | None = None
    max_usage_minutes: Minutes | None = None
    window_minutes: Minutes | None = None

    def to_values(self) -> RuleValues:
        # Ordenar no oculta duplicados y deja una huella estable para los reintentos.
        datos = self.model_dump(exclude={"operation_id"})
        return RuleValues(**{**datos, "app_packages": sorted(self.app_packages)})


class RulePatch(BaseModel):
    """Cuerpo de PATCH: subconjunto no vacío de RuleInput.

    Un parámetro en null lo retira, como pide el contrato al cambiar de tipo.
    """

    model_config = ConfigDict(extra="forbid")

    type: Literal["LONG_SESSION", "FREQUENT_USE"] | None = None
    app_packages: list[PackageName] | None = None
    enabled: StrictBool | None = None
    max_minutes: Minutes | None = None
    rest_minutes: Minutes | None = None
    max_usage_minutes: Minutes | None = None
    window_minutes: Minutes | None = None

    @model_validator(mode="after")
    def require_non_empty(self) -> "RulePatch":
        if not self.model_fields_set:
            raise ValueError("send at least one field")
        for field in ("type", "app_packages", "enabled"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self

    def to_changes(self) -> dict:
        changes = {field: getattr(self, field) for field in self.model_fields_set}
        if "app_packages" in changes:
            changes["app_packages"] = sorted(changes["app_packages"])
        return changes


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


class RuleResponse(BaseModel):
    data: RuleOut


class RuleListOut(BaseModel):
    data: list[RuleOut]
    pagination: PaginationOut
