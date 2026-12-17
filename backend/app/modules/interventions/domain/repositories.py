import uuid
from datetime import datetime
from typing import Protocol

from app.modules.interventions.domain.entities import Intervention, InterventionState


class RepositorioConsultas(Protocol):
    def obtener(self, usuario: uuid.UUID, identificador: uuid.UUID) -> Intervention | None: ...

    def contiene_posicion(self, usuario: uuid.UUID, posicion: tuple[datetime, uuid.UUID]) -> bool: ...

    def listar(
        self, usuario: uuid.UUID, desde: datetime, hasta: datetime, estado: InterventionState | None,
        posicion: tuple[datetime, uuid.UUID] | None, limite: int,
    ) -> tuple[list[Intervention], bool]: ...
