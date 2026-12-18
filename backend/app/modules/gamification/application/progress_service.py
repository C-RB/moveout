from __future__ import annotations

import uuid
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.modules.gamification.application import challenge_service
from app.modules.gamification.application.challenge_service import ChallengeService
from app.modules.gamification.application.challenge_temporal import ConfiguracionTemporal
from app.modules.gamification.domain.challenges import DayEvidence, DayState, evaluar_dia
from app.modules.gamification.domain.entities import (
    Challenge,
    EvidenciaRecepcion,
    IntervencionDetectada,
)
from app.modules.gamification.domain.progress import EstadoRacha, calcular_racha
from app.modules.gamification.domain.repositories import (
    ChallengeRepository,
    ProgressRepository,
    TrophyRepository,
)
from app.shared.logical_day import Day, dia_logico_de_fecha
from app.modules.usage.domain.promedios_semanales import DiaVentana, cobertura_del_dia
from app.modules.usage.domain.evaluacion import uso_en_intervalo


def utc_now() -> datetime:
    return challenge_service.utc_now()


@dataclass(frozen=True)
class ProgressView:
    current_streak_days: int
    best_streak_days: int
    forgiveness_available: bool
    consecutive_compliant_days_since_forgiveness: int
    active_challenge: Challenge | None
    trophies_unlocked: int
    calculated_at: datetime


class ProgressService:
    def __init__(
        self,
        progreso: ProgressRepository,
        desafios: ChallengeRepository,
        trofeos: TrophyRepository,
        commit: Callable[[], None],
        rollback: Callable[[], None],
        now: Callable[[], datetime] | None = None,
    ):
        self._progreso = progreso
        self._desafios = desafios
        self._trofeos = trofeos
        self._commit = commit
        self._rollback = rollback
        self._now = now or utc_now
        self._servicio_desafios = ChallengeService(
            desafios, commit=lambda: None, rollback=lambda: None, now=self._now,
        )

    def obtener(self, user_id: uuid.UUID) -> ProgressView:
        try:
            self._desafios.bloquear_usuario(user_id)
            ahora = self._now().astimezone(UTC)
            alta = self._progreso.fecha_alta(user_id)
            if alta is None:
                raise RuntimeError("La cuenta autenticada no tiene fecha de alta")
            temporal = ConfiguracionTemporal(*self._desafios.configuracion(user_id))
            dias = self._evaluar_dias(user_id, alta, ahora, temporal)
            racha = calcular_racha(dias)
            self._progreso.guardar_racha(
                user_id,
                racha_actual=racha.current_streak_days,
                mejor_racha=racha.best_streak_days,
                perdon_disponible=racha.forgiveness_available,
                dias_cumplidos_desde_perdon=(
                    racha.consecutive_compliant_days_since_forgiveness
                ),
                actualizado_en=ahora,
            )
            desafio = self._servicio_desafios.resolver_vigente(
                user_id, ahora, temporal, degradar_periodo=True,
            )
            trofeos = self._trofeos.count_unlocked(user_id)
            self._commit()
            return ProgressView(
                current_streak_days=racha.current_streak_days,
                best_streak_days=racha.best_streak_days,
                forgiveness_available=racha.forgiveness_available,
                consecutive_compliant_days_since_forgiveness=(
                    racha.consecutive_compliant_days_since_forgiveness
                ),
                active_challenge=desafio,
                trophies_unlocked=trofeos,
                calculated_at=ahora,
            )
        except Exception:
            self._rollback()
            raise

    def _evaluar_dias(
        self,
        user_id: uuid.UUID,
        alta: datetime,
        ahora: datetime,
        temporal: ConfiguracionTemporal,
    ) -> list[DayState]:
        entradas = self._dias_elegibles(temporal, alta, ahora)
        dias = [entrada for entrada in entradas if isinstance(entrada, Day)]
        if not dias:
            return [
                DayState(
                    logical_day=entrada,
                    ends_at=datetime.combine(entrada + timedelta(days=1), datetime.min.time(), tzinfo=UTC),
                    status="INSUFICIENTE",
                )
                for entrada in entradas
            ]

        desde = min(dia.starts_at for dia in dias)
        hasta = max(dia.ends_at for dia in dias)
        sesiones = self._desafios.sesiones(user_id, desde, hasta)
        coberturas = self._desafios.coberturas(user_id, desde, hasta)
        recompensas = self._desafios.recompensas(
            user_id, dias[0].logical_day, dias[-1].logical_day,
        )
        pausas = self._desafios.pausas_completadas(user_id, desde, hasta)
        detectadas = self._progreso.intervenciones_detectadas(user_id, desde, hasta)
        evidencias = self._progreso.evidencias_recepcion(user_id, desde, hasta)

        inicios = [dia.starts_at for dia in dias]

        def dia_de(instante: datetime) -> Day | None:
            indice = bisect_right(inicios, instante) - 1
            if indice < 0:
                return None
            dia = dias[indice]
            return dia if dia.starts_at <= instante < dia.ends_at else None

        positivas: dict[date, set[uuid.UUID]] = defaultdict(set)
        completadas: dict[date, set[uuid.UUID]] = defaultdict(set)
        ambiguas: set[date] = set()
        detectadas_por_intervencion: dict[uuid.UUID, date] = {}
        for intervencion in detectadas:
            dia = dia_de(intervencion.occurred_at)
            if dia is not None:
                detectadas_por_intervencion[intervencion.id] = dia.logical_day

        for pausa in pausas:
            if pausa.origin != "INTERVENTION" or pausa.intervention_id is None:
                continue
            dia = dia_de(pausa.occurred_at)
            if dia is not None:
                completadas[dia.logical_day].add(pausa.intervention_id)

        por_intervencion: dict[uuid.UUID, list[EvidenciaRecepcion]] = defaultdict(list)
        for evidencia in evidencias:
            por_intervencion[evidencia.intervencion_id].append(evidencia)

        for intervencion_id in set(detectadas_por_intervencion) | set(por_intervencion):
            eventos = por_intervencion.get(intervencion_id, [])
            positivos = [evento for evento in eventos if evento.tipo == "POSITIVA"]
            inciertos = [evento for evento in eventos if evento.tipo == "INCIERTA"]
            for evento in positivos:
                dia = dia_de(evento.occurred_at)
                if dia is not None:
                    positivas[dia.logical_day].add(intervencion_id)
            for evento in inciertos:
                dia = dia_de(evento.occurred_at)
                if dia is not None:
                    ambiguas.add(dia.logical_day)
            if not positivos and (not eventos or inciertos):
                dia_deteccion = detectadas_por_intervencion.get(intervencion_id)
                if dia_deteccion is not None:
                    ambiguas.add(dia_deteccion)

        estados: list[DayState] = []
        for entrada in entradas:
            if not isinstance(entrada, Day):
                estados.append(DayState(
                    logical_day=entrada,
                    ends_at=datetime.combine(
                        entrada + timedelta(days=1), datetime.min.time(), tzinfo=UTC,
                    ),
                    status="INSUFICIENTE",
                ))
                continue
            dia = entrada
            valores, limite_ok = temporal.limite_estricto_dia(dia)
            limite_configurado = limite_ok and bool(valores.app_packages)
            uso = None
            limite_efectivo = None
            cobertura_ok = False
            if limite_configurado:
                uso = sum(
                    uso_en_intervalo(
                        [sesion for sesion in sesiones if sesion.app_package == app],
                        dia.starts_at,
                        dia.ends_at,
                    )[0]
                    for app in valores.app_packages
                )
                ventana = DiaVentana(dia.starts_at, dia.ends_at)
                cobertura_ok = all(
                    cobertura_del_dia(
                        ventana,
                        [cobertura for cobertura in coberturas if cobertura.app_package == app],
                    )
                    for app in valores.app_packages
                )
                extra = sum(recompensas.get(dia.logical_day, []))
                limite_efectivo = (valores.base_minutes + extra) * 60
            recibidas = positivas.get(dia.logical_day, set())
            completadas_dia = completadas.get(dia.logical_day, set())
            estados.append(evaluar_dia(DayEvidence(
                logical_day=dia.logical_day,
                ends_at=dia.ends_at,
                closed=True,
                day_verifiable=True,
                limit_configured=limite_configurado,
                coverage_complete=cobertura_ok,
                usage_seconds=uso,
                effective_limit_seconds=limite_efectivo,
                received_intervention=bool(recibidas),
                ambiguous_intervention=dia.logical_day in ambiguas,
                completed_proposed_pause=bool(recibidas & completadas_dia),
            )))
        return estados

    def _dias_elegibles(
        self,
        temporal: ConfiguracionTemporal,
        alta: datetime,
        ahora: datetime,
    ) -> list[Day | date]:
        candidatos = temporal.candidatos_frontera()
        fechas_alta: list[date] = []
        fechas_ahora: list[date] = []
        for zona, _ in candidatos:
            try:
                info = ZoneInfo(zona)
            except (ZoneInfoNotFoundError, ValueError):
                continue
            fechas_alta.append(alta.astimezone(info).date())
            fechas_ahora.append(ahora.astimezone(info).date())
        if not fechas_alta:
            fechas_alta.append(alta.astimezone(UTC).date())
            fechas_ahora.append(ahora.astimezone(UTC).date())
        inicio = min(fechas_alta) - timedelta(days=1)
        fin = max(fechas_ahora) + timedelta(days=1)
        if inicio > fin:
            return []

        entradas: dict[date, Day | date] = {}
        fecha = inicio
        while fecha <= fin:
            dia = temporal.resolver_dia(fecha)
            if dia is not None:
                if dia.starts_at >= alta and dia.ends_at <= ahora:
                    entradas[fecha] = dia
            elif self._hueco_cerrado(temporal, fecha, alta, ahora):
                entradas[fecha] = fecha
            fecha += timedelta(days=1)

        # Cualquier fecha ausente entre dos días verificables es un hueco que corta la racha.
        if entradas:
            fechas = sorted(entradas)
            cursor = fechas[0]
            while cursor <= fechas[-1]:
                entradas.setdefault(cursor, cursor)
                cursor += timedelta(days=1)
        return [entradas[fecha] for fecha in sorted(entradas)]

    @staticmethod
    def _hueco_cerrado(
        temporal: ConfiguracionTemporal,
        fecha: date,
        alta: datetime,
        ahora: datetime,
    ) -> bool:
        dias: list[Day] = []
        for zona, reinicio in temporal.candidatos_frontera():
            try:
                dias.append(dia_logico_de_fecha(fecha, zona, reinicio))
            except (OverflowError, ValueError, KeyError, ZoneInfoNotFoundError):
                return False
        return bool(dias) and all(
            dia.starts_at >= alta and dia.ends_at <= ahora for dia in dias
        )
