import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace

from app.modules.interventions.domain.entities import RewardDecision
from app.modules.pauses.domain.entities import Pause
from app.modules.pauses.domain.repositorios_resultados import CupoDiario, RepositorioRecompensas, RepositorioResultados
from app.modules.pauses.domain.repositories import PauseRepository
from app.modules.pauses.domain.resultados import OBSERVACIONES_PARA_ADAPTAR, Adaptacion, ResultadoPausa, adaptar
from app.shared.acknowledgement import Acknowledgement
from app.shared.errors import ApiError

MINUTOS_POR_PAUSA = 5
NO_ELEGIBLE = RewardDecision(reason="NOT_ELIGIBLE", reward=None)


@dataclass(frozen=True)
class RespuestaResultado:
    ack: Acknowledgement
    pausa: Pause
    decision: RewardDecision
    adaptacion: Adaptacion


def _rechazar(campo: str, motivo: str) -> ApiError:
    return ApiError(422, "VALIDATION_ERROR", [{"field": campo, "issue": motivo}])


class ServicioResultados:
    def __init__(
        self,
        pausas: PauseRepository,
        resultados: RepositorioResultados,
        recompensas: RepositorioRecompensas,
        cupo: CupoDiario,
        confirmar: Callable[[], None],
    ):
        self._pausas = pausas
        self._resultados = resultados
        self._recompensas = recompensas
        self._cupo = cupo
        self._confirmar = confirmar

    def registrar(self, usuario_id: uuid.UUID, pausa_id: uuid.UUID, resultado: ResultadoPausa) -> RespuestaResultado:
        # El bloqueo cubre reintentos y premios simultáneos de la misma persona.
        self._pausas.lock_user(usuario_id)
        pausa = self._pausas.get(usuario_id, pausa_id)
        if pausa is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")

        previo = self._resultados.obtener(resultado.event_id)
        if previo is not None:
            return self._reintento(usuario_id, pausa, resultado, previo.resultado, previo.received_at)

        self._validar(pausa, resultado)
        recibido = self._resultados.agregar(resultado)
        if recibido is None:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT")

        pausa = self._cerrar_si_termina(pausa, resultado)
        decision = self._decidir_recompensa(usuario_id, pausa, resultado)
        respuesta = RespuestaResultado(
            Acknowledgement(resultado.event_id, "ACCEPTED", recibido),
            pausa,
            decision,
            self._adaptacion(usuario_id, pausa),
        )
        self._confirmar()
        return respuesta

    def _reintento(
        self, usuario_id: uuid.UUID, pausa: Pause, resultado: ResultadoPausa, original: ResultadoPausa, recibido
    ) -> RespuestaResultado:
        # También cubre el UUID de otra persona, sin revelar su resultado.
        if original != resultado:
            raise ApiError(409, "IDEMPOTENCY_CONFLICT")
        decision = self._recompensas.decision_de_pausa(pausa.id) or NO_ELEGIBLE
        return RespuestaResultado(
            Acknowledgement(resultado.event_id, "DUPLICATE", recibido),
            pausa,
            decision,
            self._adaptacion(usuario_id, pausa),
        )

    def _validar(self, pausa: Pause, resultado: ResultadoPausa) -> None:
        if pausa.state != "STARTED":
            raise ApiError(409, "INVALID_STATE")
        if resultado.occurred_at < pausa.started_at:
            raise _rechazar("occurred_at", "before_pause_start")
        configuracion = pausa.configuration
        if resultado.series_completadas > configuracion.sets:
            raise _rechazar("sets_completed", "above_configuration")
        if resultado.desenlace == "COMPLETED":
            self._validar_cumplimiento(pausa, resultado)

    def _validar_cumplimiento(self, pausa: Pause, resultado: ResultadoPausa) -> None:
        configuracion = pausa.configuration
        if resultado.series_completadas != configuracion.sets:
            raise _rechazar("sets_completed", "incomplete")
        if configuracion.repetitions is not None:
            if resultado.repeticiones_contadas < configuracion.sets * configuracion.repetitions:
                raise _rechazar("repetitions_counted", "incomplete")
        elif resultado.segundos_activos < configuracion.sets * configuracion.active_seconds:
            raise _rechazar("active_seconds", "incomplete")

    def _cerrar_si_termina(self, pausa: Pause, resultado: ResultadoPausa) -> Pause:
        if not resultado.termina_la_pausa:
            return pausa
        self._pausas.cambiar_estado(pausa.id, resultado.desenlace)
        return replace(pausa, state=resultado.desenlace)

    def _decidir_recompensa(self, usuario_id: uuid.UUID, pausa: Pause, resultado: ResultadoPausa) -> RewardDecision:
        # Solo una pausa completada se evalúa; la decisión queda guardada para los reintentos.
        if resultado.desenlace != "COMPLETED":
            return NO_ELEGIBLE
        if pausa.intervention_id is not None:
            self._recompensas.completar_intervencion(pausa.intervention_id)
        decision = self._conceder_si_cabe(usuario_id, pausa, resultado)
        self._recompensas.registrar_decision(usuario_id, pausa.intervention_id, pausa.id, decision)
        return decision

    def _conceder_si_cabe(self, usuario_id: uuid.UUID, pausa: Pause, resultado: ResultadoPausa) -> RewardDecision:
        # El día lógico es el del hecho original, no el de la sincronización.
        cupo = self._cupo.hoy(usuario_id, resultado.occurred_at)
        if not cupo.habilitado:
            return NO_ELEGIBLE
        if cupo.concesiones_restantes == 0:
            return RewardDecision(reason="DAILY_CAP", reward=None)
        premio = self._recompensas.conceder(
            usuario_id, pausa.id, resultado.event_id, cupo.dia_logico, MINUTOS_POR_PAUSA
        )
        return RewardDecision(reason="GRANTED", reward=premio)

    def _adaptacion(self, usuario_id: uuid.UUID, pausa: Pause) -> Adaptacion:
        desenlaces = self._resultados.desenlaces_recientes(usuario_id, pausa.exercise_id, OBSERVACIONES_PARA_ADAPTAR)
        return adaptar(desenlaces)
