import uuid
from datetime import UTC, datetime

from app.modules.usage.domain.entities import UsageEvent
from app.modules.usage.domain.repositories import RepositorioHistorialUso
from app.shared.errors import ApiError
from app.shared.pagination import decode_cursor, encode_cursor


def _posicion(cursor: str) -> tuple[datetime, uuid.UUID]:
    marca, evento_id = decode_cursor(cursor)
    try:
        inicio = datetime.fromisoformat(marca)
    except ValueError:
        raise ApiError(400, "INVALID_CURSOR")
    if inicio.tzinfo != UTC or encode_cursor(marca, evento_id) != cursor:
        raise ApiError(400, "INVALID_CURSOR")
    return inicio, evento_id


class HistorialUso:
    def __init__(self, eventos: RepositorioHistorialUso):
        self._eventos = eventos

    def listar(
        self,
        usuario_id: uuid.UUID,
        desde: datetime,
        hasta: datetime,
        paquete: str | None,
        cursor: str | None,
        limite: int,
    ) -> tuple[list[UsageEvent], str | None]:
        if desde >= hasta:
            raise ApiError(422, "VALIDATION_ERROR", [{"field": "to", "issue": "must_be_after_from"}])
        posicion = _posicion(cursor) if cursor is not None else None
        encontrados = self._eventos.buscar(usuario_id, desde, hasta, paquete, posicion, limite + 1)
        pagina = encontrados[:limite]
        siguiente = None
        if len(encontrados) > limite:
            ultimo = pagina[-1]
            siguiente = encode_cursor(ultimo.session_started_at.astimezone(UTC).isoformat(), ultimo.event_id)
        return pagina, siguiente
