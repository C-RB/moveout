import uuid
from datetime import datetime
from typing import Protocol

from app.modules.contexts.domain.entities import ActiveContext, Context, ContextEvent, ContextValues


class ContextRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def ubicacion_permitida(self, user_id: uuid.UUID, instante: datetime | None = None) -> bool: ...

    def incrementar_configuracion(self, user_id: uuid.UUID) -> None: ...

    def find(
        self, user_id: uuid.UUID, after: tuple[str, uuid.UUID] | None, limit: int
    ) -> list[Context]:
        """Por nombre y luego id, para el cursor."""

    def get(self, user_id: uuid.UUID, context_id: uuid.UUID) -> Context | None: ...

    def buscar_creacion(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, valores: ContextValues, *,
        coordenadas_exactas: bool,
    ) -> tuple[uuid.UUID, bool | None] | None:
        """Recurso y coincidencia de la solicitud. Sin huella histórica, la coincidencia es None."""

    def add(self, context: Context, operation_id: uuid.UUID) -> None: ...

    def replace(self, context: Context, expected_version: int) -> bool:
        """False si la versión ya cambió."""

    def delete(self, user_id: uuid.UUID, context_id: uuid.UUID, expected_version: int) -> bool:
        """False si la versión ya cambió o el recurso no es del usuario."""


class ActiveContextRepository(Protocol):
    def get(self, user_id: uuid.UUID) -> ActiveContext: ...

    def registrar_acuse(self, evento: ContextEvent) -> tuple[datetime, bool, bool | None]:
        """Recepción, si es nuevo y si coincide la huella (None si se desconoce)."""

    def upsert(self, user_id: uuid.UUID, event: ContextEvent, received_at: datetime) -> None: ...
