import uuid
from collections.abc import Callable

from app.modules.privacy.domain.entities import ConsentEvent
from app.modules.privacy.domain.repositories import ConsentRepository
from app.shared.acknowledgement import Acknowledgement
from app.shared.errors import ApiError


class ConsentService:
    def __init__(self, consentimientos: ConsentRepository, commit: Callable[[], None]):
        self._consentimientos = consentimientos
        self._commit = commit

    def vigentes(self, user_id: uuid.UUID) -> list[ConsentEvent]:
        return self._consentimientos.vigentes(user_id)

    def registrar(self, evento: ConsentEvent) -> tuple[Acknowledgement, str]:
        self._consentimientos.lock_user(evento.user_id)
        recepcion = self._consentimientos.insertar(evento)
        if recepcion is not None and evento.state == "GRANTED" and evento.occurred_at > recepcion:
            raise ApiError(422, "VALIDATION_ERROR", [{"field": "occurred_at", "issue": "future"}])
        nuevo = recepcion is not None
        if recepcion is None:
            previo = self._consentimientos.buscar(evento.event_id)
            if previo is None:
                raise ApiError(422, "VALIDATION_ERROR", [
                    {"field": "purpose_code", "issue": "unknown_purpose_or_version"}
                ])
            original, recepcion = previo
            if original != evento:
                raise ApiError(409, "IDEMPOTENCY_CONFLICT")
            if recepcion is None:
                raise ApiError(409, "INVALID_STATE", [
                    {"field": "received_at", "issue": "unknown_historical_receipt"}
                ])

        vigente, = self._consentimientos.vigentes(evento.user_id, evento.purpose_code)
        if nuevo:
            if evento.purpose_code == "LOCATION" and evento.state == "REVOKED":
                if vigente == evento:
                    self._consentimientos.desactivar_ubicacion(evento.user_id)
                elif vigente.state == "GRANTED":
                    self._consentimientos.retirar_seleccion_anterior(evento.user_id)
            self._commit()
        ack = Acknowledgement(evento.event_id, "ACCEPTED" if nuevo else "DUPLICATE", recepcion)
        return ack, vigente.state
