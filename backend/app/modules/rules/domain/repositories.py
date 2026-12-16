import uuid
from typing import Protocol

from app.modules.rules.domain.entities import Rule, RuleValues


class RuleRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def incrementar_configuracion(self, user_id: uuid.UUID) -> None: ...

    def find(
        self,
        user_id: uuid.UUID,
        enabled: bool | None,
        after: tuple[str, uuid.UUID] | None,
        limit: int,
    ) -> list[Rule]:
        """Reglas no eliminadas, por tipo y luego id, para el cursor."""

    def get(self, user_id: uuid.UUID, rule_id: uuid.UUID) -> Rule | None:
        """None si no existe, es de otra persona o está eliminada."""

    def buscar_creacion(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, values: RuleValues
    ) -> tuple[uuid.UUID, bool] | None:
        """Regla creada con ese operation_id y si la solicitud coincide con la original."""

    def add(self, rule: Rule, operation_id: uuid.UUID) -> None: ...

    def replace(self, rule: Rule, expected_version: int) -> bool:
        """False si la versión ya cambió o la regla se eliminó."""

    def soft_delete(self, user_id: uuid.UUID, rule_id: uuid.UUID, expected_version: int) -> bool:
        """False si la versión ya cambió o la regla ya estaba eliminada."""
