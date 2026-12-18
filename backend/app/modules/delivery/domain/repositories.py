import uuid
from datetime import datetime
from typing import Protocol

from app.modules.delivery.domain.entities import EventoEntrega, EventoEntregaGuardado


class RepositorioEntregas(Protocol):
    def bloquear_usuario(self, usuario_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def existe_intervencion(self, usuario_id: uuid.UUID, intervencion_id: uuid.UUID) -> bool:
        """False si no existe o es de otra persona."""

    def agregar(self, evento: EventoEntrega) -> datetime | None:
        """Fecha de recepción, o None si el `event_id` ya estaba registrado."""

    def obtener(self, event_id: uuid.UUID) -> EventoEntregaGuardado: ...

    def ultimo_desenlace(self, intervencion_id: uuid.UUID) -> str:
        """Desenlace del evento que ocurrió más tarde, aunque haya llegado antes."""
