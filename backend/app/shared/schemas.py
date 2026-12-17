import re
import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import AwareDatetime, BaseModel, BeforeValidator

from app.shared.acknowledgement import Acknowledgement


def _require_utc_text(value: object) -> object:
    if not (isinstance(value, str) and value.endswith("Z")):
        raise ValueError("must be a UTC instant ending in Z")
    # Pydantic trunca la fracción a microsegundos antes de comparar los eventos.
    if re.search(r"[.,][0-9]{6}0*[1-9]", value):
        raise ValueError("El instante debe poder representarse en microsegundos")
    return value


# El contrato no admite marcas numéricas ni otras zonas horarias.
Instant = Annotated[AwareDatetime, BeforeValidator(_require_utc_text)]


def _validar_sintaxis_instante(valor: object) -> object:
    if not isinstance(valor, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?Z", valor
    ):
        raise ValueError("Se requiere un instante UTC con fecha, hora, segundos y sufijo Z")
    return valor


InstantEstricto = Annotated[Instant, BeforeValidator(_validar_sintaxis_instante)]


class ApiErrorOut(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]]
    request_id: str


class ErrorResponse(BaseModel):
    error: ApiErrorOut


class PaginationOut(BaseModel):
    next_cursor: str | None
    has_more: bool

    @classmethod
    def after(cls, next_cursor: str | None) -> "PaginationOut":
        return cls(next_cursor=next_cursor, has_more=next_cursor is not None)


class AckOut(BaseModel):
    event_id: uuid.UUID
    status: str
    received_at: datetime

    @classmethod
    def from_acknowledgement(cls, ack: Acknowledgement) -> "AckOut":
        return cls(event_id=ack.event_id, status=ack.status, received_at=ack.received_at)


class AckResponse(BaseModel):
    data: AckOut
