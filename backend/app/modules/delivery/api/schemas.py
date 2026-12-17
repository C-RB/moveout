import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from app.modules.delivery.application.servicio_entregas import ResultadoEntrega
from app.modules.delivery.domain.entities import EventoEntrega
from app.shared.schemas import AckOut, Instant

MAX_MOTIVO = 500
Nivel = Literal["SUAVE", "INSISTENCIA", "LIMITACION"]


class EventoEntregaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: uuid.UUID
    occurred_at: Instant
    channel: Literal["NOTIFICATION", "OVERLAY", "ACCESS_LIMITATION"]
    outcome: Literal["PRESENTED", "FAILED", "UNKNOWN"]
    requested_level: Nivel
    applied_level: Nivel
    # Opcional, pero el contrato no admite enviarlo como null.
    reason: StrictStr = Field(default=None, pattern=r"^[^\x00]*$", max_length=MAX_MOTIVO)

    def a_evento(self, intervencion_id: uuid.UUID) -> EventoEntrega:
        return EventoEntrega(
            event_id=self.event_id,
            intervencion_id=intervencion_id,
            occurred_at=self.occurred_at,
            canal=self.channel,
            desenlace=self.outcome,
            nivel_solicitado=self.requested_level,
            nivel_aplicado=self.applied_level,
            motivo=self.reason,
        )


class EntregaOut(BaseModel):
    ack: AckOut
    intervention_id: uuid.UUID
    last_delivery_outcome: str

    @classmethod
    def desde_resultado(cls, resultado: ResultadoEntrega) -> "EntregaOut":
        return cls(
            ack=AckOut.from_acknowledgement(resultado.ack),
            intervention_id=resultado.intervencion_id,
            last_delivery_outcome=resultado.ultimo_desenlace,
        )


class EntregaResponse(BaseModel):
    data: EntregaOut
