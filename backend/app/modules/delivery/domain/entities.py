import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class EventoEntrega:
    event_id: uuid.UUID
    intervencion_id: uuid.UUID
    occurred_at: datetime
    canal: str
    desenlace: str
    nivel_solicitado: str
    nivel_aplicado: str
    motivo: str | None


@dataclass(frozen=True)
class EventoEntregaGuardado:
    evento: EventoEntrega
    received_at: datetime
