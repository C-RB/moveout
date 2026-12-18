import uuid
from collections.abc import Callable
from dataclasses import dataclass

from app.modules.delivery.domain.entities import EventoEntrega
from app.modules.delivery.domain.repositories import RepositorioEntregas
from app.shared.acknowledgement import Acknowledgement
from app.shared.errors import ApiError


@dataclass(frozen=True)
class ResultadoEntrega:
    ack: Acknowledgement
    intervencion_id: uuid.UUID
    ultimo_desenlace: str


class ServicioEntregas:
    def __init__(self, entregas: RepositorioEntregas, confirmar: Callable[[], None]):
        self._entregas = entregas
        self._confirmar = confirmar

    def registrar(self, usuario_id: uuid.UUID, evento: EventoEntrega) -> ResultadoEntrega:
        # El bloqueo hace que el "último desenlace" no dependa de qué petición termina antes.
        self._entregas.bloquear_usuario(usuario_id)
        if not self._entregas.existe_intervencion(usuario_id, evento.intervencion_id):
            raise ApiError(404, "RESOURCE_NOT_FOUND")

        recibido = self._entregas.agregar(evento)
        if recibido is None:
            ack = self._reconocer_reintento(evento)
        else:
            ack = Acknowledgement(evento.event_id, "ACCEPTED", recibido)
        resultado = ResultadoEntrega(ack, evento.intervencion_id, self._entregas.ultimo_desenlace(evento.intervencion_id))
        self._confirmar()
        return resultado

    def _reconocer_reintento(self, evento: EventoEntrega) -> Acknowledgement:
        original = self._entregas.obtener(evento.event_id)
        # También cubre el UUID de otra persona, sin revelar su evento.
        if original.evento != evento:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT")
        return Acknowledgement(evento.event_id, "DUPLICATE", original.received_at)
