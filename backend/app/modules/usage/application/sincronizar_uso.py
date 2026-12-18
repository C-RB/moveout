import logging
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import fields, replace
from datetime import datetime

from app.modules.accounts.domain.repositories import ConfigurationRepository
from app.modules.contexts.domain.repositories import ActiveContextRepository
from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues
from app.modules.daily_limit.domain.repositories import DailyLimitRepository
from app.modules.daily_limit.domain.rules import DEFAULT_TIME_ZONE, effective_values
from app.modules.rules.domain.entities import FREQUENT_USE, LONG_SESSION, Rule
from app.modules.rules.domain.repositories import RuleRepository
from app.modules.sync.domain.repositories import ConfigVersionRepository
from app.modules.usage.domain.entities import EventoUso, ResultadoUso, UsoRegistrado
from app.modules.usage.domain.evaluacion import inicio_ventana, uso_en_intervalo, uso_sesion_larga
from app.modules.usage.domain.repositories import RepositorioLoteUso
from app.shared.acknowledgement import Acknowledgement
from app.shared.logical_day import Day, calcular_dia_logico
from app.shared.pagination import MAX_LIMIT

logger = logging.getLogger(__name__)


def _rechazar(evento: EventoUso, codigo: str, campo: str) -> ResultadoUso:
    return ResultadoUso(evento.event_id, "REJECTED", evento.local_intervention_id, codigo=codigo, campo=campo)


def _limite_en(limite: DailyLimit | None, instante: datetime) -> tuple[DailyLimitValues, bool]:
    valores = effective_values(limite, instante)
    if limite is None or (limite.pending and limite.pending.effective_from <= instante):
        return valores, False
    if limite.version == 1 and limite.updated_at and instante < limite.updated_at:
        return effective_values(None, instante), False
    if limite.effective_from is not None:
        return valores, instante < limite.effective_from
    # En filas anteriores a 0012, la revisión 2 con pendiente aún conserva el primer límite.
    anterior_a_edicion = limite.updated_at is not None and instante < limite.updated_at
    return valores, anterior_a_edicion and (limite.version > 2 or limite.pending is None)


class SincronizarUso:
    def __init__(
        self, lotes: RepositorioLoteUso, limites: DailyLimitRepository, reglas: RuleRepository,
        configuraciones: ConfigurationRepository, versiones: ConfigVersionRepository,
        contextos: ActiveContextRepository, confirmar: Callable[[], None],
    ):
        self._lotes = lotes
        self._limites = limites
        self._reglas = reglas
        self._configuraciones = configuraciones
        self._versiones = versiones
        self._contextos = contextos
        self._confirmar = confirmar

    def ejecutar(self, usuario: uuid.UUID, entradas: list[EventoUso | ResultadoUso]) -> list[ResultadoUso]:
        eventos = [e for e in entradas if isinstance(e, EventoUso)]
        if not eventos:
            return [e for e in entradas if isinstance(e, ResultadoUso)]

        recepcion = self._lotes.bloquear(usuario)
        registrados = self._lotes.registrados(
            usuario, {e.event_id for e in eventos},
            {e.local_intervention_id for e in eventos if e.local_intervention_id is not None},
        )
        previos = {r.evento.event_id: r for r in registrados}
        locales = defaultdict(set)
        for anterior in registrados:
            if anterior.evento.local_intervention_id is not None:
                locales[anterior.evento.local_intervention_id].add(anterior.evento.event_id)

        nuevos: dict[uuid.UUID, EventoUso] = {}
        posiciones: list[ResultadoUso | tuple[uuid.UUID, bool]] = []
        for entrada in entradas:
            if isinstance(entrada, ResultadoUso):
                posiciones.append(entrada)
                continue
            previo = previos.get(entrada.event_id)
            if previo:
                posiciones.append(self._repetir(entrada, previo, locales[entrada.local_intervention_id]))
                continue
            primero = nuevos.get(entrada.event_id)
            if primero is not None:
                posiciones.append(
                    (entrada.event_id, True) if primero == entrada
                    else _rechazar(entrada, "IDEMPOTENCY_CONFLICT", "event_id"),
                )
                continue
            local = entrada.local_intervention_id
            if local is not None and locales[local]:
                posiciones.append(_rechazar(entrada, "IDEMPOTENCY_CONFLICT", "local_intervention_id"))
                continue
            nuevos[entrada.event_id] = entrada
            if local is not None:
                locales[local].add(entrada.event_id)
            posiciones.append((entrada.event_id, False))

        evaluados = self._evaluar(usuario, nuevos.values(), recepcion) if nuevos else {}
        self._confirmar()
        resultados = []
        for posicion in posiciones:
            if isinstance(posicion, ResultadoUso):
                resultados.append(posicion)
                continue
            identificador, repetido = posicion
            resultado = evaluados[identificador]
            if repetido and resultado.ack is not None:
                resultado = replace(resultado, status="DUPLICATE", ack=replace(resultado.ack, status="DUPLICATE"))
            resultados.append(resultado)
        logger.info("Lote de uso sincronizado", extra={"resultados_uso": dict(Counter(r.status for r in resultados))})
        return resultados

    @staticmethod
    def _repetir(evento: EventoUso, previo: UsoRegistrado, locales: set[uuid.UUID]) -> ResultadoUso:
        if any(getattr(evento, f.name) != getattr(previo.evento, f.name) for f in fields(EventoUso)):
            return _rechazar(evento, "IDEMPOTENCY_CONFLICT", "event_id")
        if evento.local_intervention_id is not None and (
            len(locales) > 1 or (not previo.reconciliado and previo.intervencion is None)
        ):
            return _rechazar(evento, "INVALID_STATE", "local_intervention_id")
        return ResultadoUso(
            evento.event_id, "DUPLICATE", evento.local_intervention_id, previo.intervencion,
            Acknowledgement(evento.event_id, "DUPLICATE", previo.recepcion),
        )

    def _reglas_por_app(self, usuario: uuid.UUID, apps: set[str]) -> dict[str, list[Rule]]:
        por_app = defaultdict(list)
        cursor = None
        while True:
            pagina = self._reglas.find(usuario, True, cursor, MAX_LIMIT)
            for regla in pagina:
                for app in apps.intersection(regla.values.app_packages):
                    por_app[app].append(regla)
            if len(pagina) < MAX_LIMIT:
                return por_app
            cursor = (pagina[-1].values.type, pagina[-1].id)

    def _evaluar(self, usuario, eventos, recepcion) -> dict[uuid.UUID, ResultadoUso]:
        eventos = sorted(eventos, key=lambda e: (e.occurred_at, e.event_id))
        apps = {e.app_package for e in eventos}
        reglas = self._reglas_por_app(usuario, apps)
        config, zona_pendiente = self._configuraciones.get_snapshot(usuario)
        version = self._versiones.current(usuario)
        contexto = self._contextos.get(usuario)
        limite = self._limites.get(usuario)
        nivel = config.intervention_level if config else "SUAVE"

        planes: dict[uuid.UUID, tuple[Day | None, DailyLimitValues, bool]] = {}
        resultados = {}
        dias, apps_diarias, inicios = set(), set(), []
        for evento in eventos:
            instante = evento.occurred_at
            valores, incierto = _limite_en(limite, instante)
            dia = None
            if evento.app_package in valores.app_packages:
                zona = config.time_zone if config else DEFAULT_TIME_ZONE
                if zona_pendiente and zona_pendiente.effective_from <= instante:
                    zona = zona_pendiente.time_zone
                elif config:
                    if config.zone_effective_from is not None:
                        incierto |= instante < config.zone_effective_from
                    elif config.version > 2:
                        incierto |= instante < config.updated_at
                if not incierto:
                    try:
                        dia = calcular_dia_logico(instante, zona, valores.reset_time)
                    except (OverflowError, ValueError):
                        incierto = True
                    if dia is not None:
                        dias.add(dia.logical_day)
                        apps_diarias.update(valores.app_packages)
                        inicios.append(dia.starts_at)
            planes[evento.event_id] = (dia, valores, incierto)
            inicios.append(evento.session_started_at)
            inicios.extend(
                inicio_ventana(instante, r.values.window_minutes)
                for r in reglas[evento.app_package] if r.values.type == FREQUENT_USE
            )

        largas = {
            app for app, aplicables in reglas.items()
            if any(r.values.type == LONG_SESSION for r in aplicables)
        }
        descanso = max(
            (r.values.rest_minutes for app in largas for r in reglas[app] if r.values.type == LONG_SESSION),
            default=0,
        )
        hasta = eventos[-1].occurred_at
        historial = defaultdict(list)
        for anterior in self._lotes.historial(
            usuario, apps_diarias | {app for app in reglas if reglas[app]}, largas, descanso, min(inicios), hasta,
        ):
            historial[anterior.app_package].append(anterior)
        recompensas = self._lotes.recompensas(usuario, dias, hasta)
        activas, limitadas = self._lotes.activas(usuario, apps)

        escrituras, intervenciones = [], []
        for evento in eventos:
            instante = evento.occurred_at
            dia, valores, incierto = planes[evento.event_id]
            historial[evento.app_package].append(evento)

            def conocidos(app):
                return [e for e in historial[app] if (e.occurred_at, e.event_id) <= (instante, evento.event_id)]

            propios = conocidos(evento.app_package)
            coincidencias, ambiguo = [], False
            for regla in reglas[evento.app_package]:
                parametros = regla.values
                if parametros.type == LONG_SESSION:
                    uso, solapado = uso_sesion_larga(evento, propios, parametros.rest_minutes)
                    umbral = parametros.max_minutes * 60
                else:
                    desde = inicio_ventana(instante, parametros.window_minutes)
                    uso, solapado = uso_en_intervalo(propios, desde, instante)
                    umbral = parametros.max_usage_minutes * 60
                ambiguo |= solapado
                if uso >= umbral:
                    coincidencias.append(regla.id)

            por_limite = False
            if dia is not None:
                consumos = [uso_en_intervalo(conocidos(app), dia.starts_at, instante) for app in valores.app_packages]
                minutos = valores.base_minutes + sum(
                    recompensa for fecha, recompensa in recompensas.get(dia.logical_day, []) if fecha <= instante
                )
                por_limite = sum(uso for uso, _ in consumos) >= minutos * 60
                ambiguo |= any(solapado for _, solapado in consumos)

            intervencion = None
            limitada_hasta = limitadas.get(evento.app_package)
            condicion = bool(coincidencias or por_limite)
            inhibida = condicion and (
                evento.app_package in activas or (limitada_hasta is not None and instante < limitada_hasta)
            )
            if condicion and not inhibida:
                intervencion = uuid.uuid4()
                intervenciones.append((evento.event_id, intervencion, por_limite, nivel, coincidencias))
                activas.add(evento.app_package)

            if inhibida:
                resultado = "INHIBIDA"
            elif intervencion:
                resultado = "CONCILIADA" if evento.local_intervention_id else "SOLO_SERVIDOR"
            else:
                resultado = "SIN_DESTINO" if evento.local_intervention_id else "SIN_DISPARADOR"
            escrituras.append((evento, {
                "revision_observada": version,
                "resultado": resultado,
                "version_cliente_difiere": evento.config_version != version,
                "version_limite_observada": limite.version if limite else None,
                "version_ajustes_observada": config.version if config else None,
                "dia_evaluado": dia.logical_day.isoformat() if dia else None,
                "reglas_servidor": [str(regla) for regla in coincidencias],
                "limite_servidor": por_limite,
                "historia_limite_incierta": incierto,
                "uso_solapado": ambiguo,
                "contexto": str(contexto.context_id) if contexto.context_id and contexto.occurred_at <= instante else None,
            }))
            resultados[evento.event_id] = ResultadoUso(
                evento.event_id, "ACCEPTED", evento.local_intervention_id, intervencion,
                Acknowledgement(evento.event_id, "ACCEPTED", recepcion),
            )
        self._lotes.guardar(usuario, recepcion, escrituras, intervenciones)
        return resultados
