import uuid
from datetime import UTC, datetime

from app.modules.interventions.domain.entities import Intervention, InterventionState
from app.modules.interventions.domain.repositories import RepositorioConsultas
from app.shared.errors import ApiError
from app.shared.pagination import decode_cursor, encode_cursor


class ConsultarIntervenciones:
    def __init__(self, repositorio: RepositorioConsultas):
        self._repositorio = repositorio

    def detalle(self, usuario: uuid.UUID, identificador: uuid.UUID) -> Intervention:
        intervencion = self._repositorio.obtener(usuario, identificador)
        if intervencion is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        return intervencion

    def listar(
        self, usuario: uuid.UUID, desde: datetime, hasta: datetime, estado: InterventionState | None,
        cursor: str | None, limite: int,
    ) -> tuple[list[Intervention], str | None]:
        if desde >= hasta:
            raise ApiError(422, "VALIDATION_ERROR", [{"field": "query.to", "issue": "must_be_after_from"}])
        posicion = self._posicion(usuario, cursor) if cursor is not None else None
        pagina, hay_mas = self._repositorio.listar(usuario, desde, hasta, estado, posicion, limite)
        siguiente = None
        if hay_mas:
            ultima = pagina[-1]
            siguiente = encode_cursor(ultima.created_at.astimezone(UTC).isoformat(), ultima.id)
        return pagina, siguiente

    def _posicion(self, usuario: uuid.UUID, cursor: str) -> tuple[datetime, uuid.UUID]:
        marca, identificador = decode_cursor(cursor)
        try:
            fecha = datetime.fromisoformat(marca)
        except ValueError:
            raise ApiError(400, "INVALID_CURSOR") from None
        posicion = fecha, identificador
        if (
            fecha.tzinfo != UTC
            or encode_cursor(fecha.isoformat(), identificador) != cursor
            or not self._repositorio.contiene_posicion(usuario, posicion)
        ):
            raise ApiError(400, "INVALID_CURSOR")
        return posicion
