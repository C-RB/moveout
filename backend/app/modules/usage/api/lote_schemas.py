import json
import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import Request
from pydantic import (
    BaseModel, ConfigDict, Field, StrictInt, StrictStr, TypeAdapter, ValidationError, ValidationInfo, field_validator,
)

from app.modules.interventions.api.schemas import UUIDContrato
from app.modules.usage.api.schemas import PATRON_PAQUETE_ANDROID
from app.modules.usage.domain.entities import EventoUso, ResultadoUso
from app.shared.errors import ApiError
from app.shared.schemas import AckOut, InstantEstricto

class EventoUsoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUIDContrato
    session_started_at: InstantEstricto
    session_ended_at: InstantEstricto
    occurred_at: InstantEstricto
    app_package: StrictStr = Field(pattern=PATRON_PAQUETE_ANDROID)
    usage_seconds: StrictInt = Field(ge=0)
    openings: StrictInt = Field(ge=0)
    config_version: StrictInt = Field(ge=1)
    local_intervention_id: UUIDContrato = Field(default=None)

    @field_validator("session_ended_at")
    @classmethod
    def validar_fin(cls, fin: datetime, info: ValidationInfo) -> datetime:
        inicio = info.data.get("session_started_at")
        if inicio is not None and fin < inicio:
            raise ValueError("El fin precede al inicio")
        return fin

    @field_validator("occurred_at")
    @classmethod
    def validar_ocurrencia(cls, instante: datetime, info: ValidationInfo) -> datetime:
        fin = info.data.get("session_ended_at")
        if fin is not None and instante < fin:
            raise ValueError("La ocurrencia precede al fin")
        return instante

    @field_validator("usage_seconds")
    @classmethod
    def validar_duracion(cls, segundos: int, info: ValidationInfo) -> int:
        inicio = info.data.get("session_started_at")
        fin = info.data.get("session_ended_at")
        if inicio is not None and fin is not None and segundos > (fin - inicio) // timedelta(seconds=1):
            raise ValueError("El uso supera la duración de la sesión")
        return segundos


class ErrorIndividual(BaseModel):
    code: str
    field: str = Field(default=None)


class AckUsoOut(AckOut):
    status: Literal["ACCEPTED", "DUPLICATE"]


class ResultadoUsoOut(BaseModel):
    event_id: uuid.UUID
    status: Literal["ACCEPTED", "DUPLICATE", "REJECTED"]
    ack: AckUsoOut | None
    intervention_id: uuid.UUID | None
    local_intervention_id: uuid.UUID | None
    error: ErrorIndividual | None

    @classmethod
    def desde_resultado(cls, resultado: ResultadoUso) -> "ResultadoUsoOut":
        return cls(
            event_id=resultado.event_id, status=resultado.status,
            ack=AckUsoOut.from_acknowledgement(resultado.ack) if resultado.ack else None,
            intervention_id=resultado.intervention_id, local_intervention_id=resultado.local_intervention_id,
            error=ErrorIndividual(code=resultado.codigo, field=resultado.campo) if resultado.codigo else None,
        )


class ResultadosUsoOut(BaseModel):
    results: list[ResultadoUsoOut]


class LoteUsoOut(BaseModel):
    data: ResultadosUsoOut


class LoteUsoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    events: list[EventoUsoIn] = Field(min_length=1, max_length=100)


_uuid = TypeAdapter(UUIDContrato)


def _constante_no_json(valor: str) -> None:
    raise ValueError(valor)


async def leer_lote_uso(solicitud: Request) -> list[EventoUso | ResultadoUso]:
    try:
        cuerpo = json.loads(await solicitud.body(), parse_constant=_constante_no_json)
    except (ValueError, RecursionError):
        raise ApiError(400, "INVALID_JSON") from None
    if not isinstance(cuerpo, dict) or set(cuerpo) != {"events"}:
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "body", "issue": "invalid_envelope"}])
    eventos = cuerpo["events"]
    if not isinstance(eventos, list) or not 1 <= len(eventos) <= 100:
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "body.events", "issue": "invalid_size_or_type"}])

    entradas: list[EventoUso | ResultadoUso] = []
    for indice, datos in enumerate(eventos):
        try:
            identificador = _uuid.validate_python(datos.get("event_id") if isinstance(datos, dict) else None)
        except ValidationError:
            raise ApiError(422, "VALIDATION_ERROR", [
                {"field": f"body.events.{indice}.event_id", "issue": "invalid_uuid"},
            ]) from None
        try:
            entradas.append(EventoUso(**EventoUsoIn.model_validate(datos).model_dump()))
        except ValidationError as error:
            campo = str(error.errors()[0]["loc"][0])
            # Las claves desconocidas son datos de entrada y no se reflejan en la respuesta.
            campo_publico = campo if campo in EventoUsoIn.model_fields else "event"
            entradas.append(ResultadoUso(identificador, "REJECTED", codigo="VALIDATION_ERROR", campo=campo_publico))
    return entradas
