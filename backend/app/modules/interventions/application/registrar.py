from collections.abc import Callable
from datetime import datetime

from app.modules.daily_limit.domain.repositories import DailyLimitRepository
from app.modules.daily_limit.domain.rules import effective_values
from app.modules.interventions.application.consultar import ConsultarIntervenciones
from app.modules.interventions.domain.entities import Intervention, InterventionEvent
from app.modules.interventions.domain.eventos import aplicar_evento
from app.modules.interventions.domain.repositories import RepositorioEventos
from app.shared.acknowledgement import Acknowledgement
from app.shared.errors import ApiError
from app.shared.logical_day import calcular_dia_logico


class RegistrarEvento:
    def __init__(
        self, consultas: ConsultarIntervenciones, eventos: RepositorioEventos,
        limites: DailyLimitRepository, commit: Callable[[], None],
    ):
        self._consultas = consultas
        self._eventos = eventos
        self._limites = limites
        self._commit = commit

    def registrar(self, evento: InterventionEvent) -> tuple[Acknowledgement, Intervention]:
        self._eventos.bloquear(evento.user_id)
        actual = self._consultas.detalle(evento.user_id, evento.intervention_id)
        acuse = self._eventos.registrar(evento)
        if acuse.status == "DUPLICATE":
            return acuse, actual

        try:
            fin = self._fin_dia(evento) if evento.action == "LIMIT_APP" else None
            resultado = aplicar_evento(actual, evento, fin)
        except OverflowError:
            raise ApiError(422, "VALIDATION_ERROR", [{"field": "body.occurred_at", "issue": "out_of_range"}]) from None
        if isinstance(resultado, str):
            raise ApiError(409, resultado)
        self._eventos.actualizar(evento.user_id, resultado)
        self._commit()
        return acuse, resultado

    def _fin_dia(self, evento: InterventionEvent) -> datetime:
        usuario, instante = evento.user_id, evento.occurred_at
        limite = effective_values(self._limites.get(usuario), instante)
        zona = self._eventos.zona_pendiente_vigente(usuario, instante) or self._limites.time_zone(usuario)
        return calcular_dia_logico(instante, zona, limite.reset_time).ends_at
