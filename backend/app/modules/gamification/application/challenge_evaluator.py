"""Evaluación de desafíos a partir de hechos confirmados y configuración verificable."""
from __future__ import annotations

import uuid
from datetime import datetime

from app.modules.gamification.domain.challenges import (
    ChallengeEvaluation,
    DayEvidence,
    DayState,
    PauseFact,
    evaluar_desafio,
    evaluar_dia,
    franja_de,
)
from app.modules.gamification.domain.entities import (
    DesafioSemanalRegistrado,
    PausaCompletadaRegistrada,
)
from app.modules.gamification.domain.repositories import ChallengeRepository
from app.modules.usage.domain.promedios_semanales import DiaVentana, cobertura_del_dia
from app.modules.usage.domain.evaluacion import uso_en_intervalo
from app.modules.gamification.application.challenge_temporal import (
    ConfiguracionTemporal,
    WeekPeriod,
)


def _pausas_unicas(raw: list[PausaCompletadaRegistrada]) -> list[PausaCompletadaRegistrada]:
    elegidas: dict[uuid.UUID, PausaCompletadaRegistrada] = {}
    for pausa in sorted(raw, key=lambda p: (p.occurred_at, p.result_id, p.pause_id)):
        elegidas.setdefault(pausa.pause_id, pausa)
    return list(elegidas.values())


class EvaluadorDesafios:
    def __init__(
        self,
        repositorio: ChallengeRepository,
        temporal: ConfiguracionTemporal,
        now: datetime,
    ):
        self._repositorio = repositorio
        self._temporal = temporal
        self._now = now

    def evaluar(
        self, asignacion: DesafioSemanalRegistrado, periodo: WeekPeriod,
    ) -> ChallengeEvaluation:
        bruto = self._repositorio.pausas_completadas(
            asignacion.user_id, periodo.start, periodo.end,
        )
        if asignacion.code == "OBJETIVO_CONSCIENTE":
            dias = self._evaluar_dias(asignacion.user_id, periodo, bruto)
            return evaluar_desafio(
                self._definicion(asignacion), (), dias,
            )
        hechos = [self._hecho_pausa(pausa, periodo) for pausa in bruto]
        return evaluar_desafio(self._definicion(asignacion), hechos)

    @staticmethod
    def _definicion(asignacion: DesafioSemanalRegistrado):
        from app.modules.gamification.domain.challenges import ChallengeDefinition

        return ChallengeDefinition(
            code=asignacion.code,
            name=asignacion.name,
            condition=asignacion.condition,
            meta=asignacion.target,
        )

    @staticmethod
    def _hecho_pausa(
        pausa: PausaCompletadaRegistrada, periodo: WeekPeriod,
    ) -> PauseFact:
        dia = periodo.day_at(pausa.occurred_at)
        temporal_ok = dia is not None
        franja = franja_de(pausa.occurred_at, dia.time_zone) if dia is not None else None
        tipo_giro = pausa.spin_pause_type
        giro_valido = bool(
            pausa.spin_id is not None
            and pausa.spin_owner_ok
            and pausa.spin_outcome == "ACTIVITY"
            and pausa.spin_accepted is True
            and pausa.spin_discarded is False
            and tipo_giro is not None
            and tipo_giro == pausa.pause_type
        )
        propuesta = (
            pausa.intervention_id
            if pausa.origin == "INTERVENTION" and pausa.intervention_id is not None
            else None
        )
        aplazada = bool(
            (pausa.intervention_postponements or 0) > 0
            or pausa.intervention_has_postpone_event
        )
        return PauseFact(
            pause_id=pausa.pause_id,
            result_id=pausa.result_id,
            occurred_at=pausa.occurred_at,
            logical_day=dia.logical_day if dia is not None else None,
            franja=franja,
            intervention_id=propuesta,
            pause_type=pausa.pause_type,
            spin_id=pausa.spin_id,
            spin_type=tipo_giro if giro_valido else None,
            spin_valid=giro_valido,
            intervention_postponed=aplazada,
            temporal_verified=temporal_ok,
        )

    def _evaluar_dias(
        self,
        user_id: uuid.UUID,
        periodo: WeekPeriod,
        pausas_brutas: list[PausaCompletadaRegistrada],
    ) -> list[DayState]:
        intervenciones = self._repositorio.intervenciones(user_id, periodo.start, periodo.end)
        sesiones = self._repositorio.sesiones(user_id, periodo.start, periodo.end)
        coberturas = self._repositorio.coberturas(user_id, periodo.start, periodo.end)
        recompensas = self._repositorio.recompensas(
            user_id, periodo.week_start, periodo.days[-1].logical_day,
        )

        intervenciones_por_dia: dict[object, list] = {}
        for intervencion in intervenciones:
            dia = periodo.day_at(intervencion.occurred_at)
            if dia is not None:
                intervenciones_por_dia.setdefault(dia.logical_day, []).append(intervencion)

        completadas_por_dia: dict[object, set[uuid.UUID]] = {}
        for pausa in _pausas_unicas(pausas_brutas):
            if pausa.origin != "INTERVENTION" or pausa.intervention_id is None:
                continue
            dia = periodo.day_at(pausa.occurred_at)
            if dia is not None:
                completadas_por_dia.setdefault(dia.logical_day, set()).add(
                    pausa.intervention_id
                )

        estados: list[DayState] = []
        for dia in periodo.days:
            cerrado = dia.ends_at <= self._now
            if not cerrado:
                estados.append(DayState(dia.logical_day, dia.ends_at, "ABIERTO"))
                continue
            valores, limite_ok = self._temporal.limite_estricto_dia(dia)
            limite_configurado = self._temporal.limite_bruto is not None and limite_ok
            cobertura_ok = False
            uso = None
            limite_efectivo = None
            if limite_configurado:
                # El límite es compartido: cada app aporta su consumo atribuido al día,
                # con la misma atribución de #25 (sin deduplicar apps distintas entre sí).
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
                        [c for c in coberturas if c.app_package == app],
                    )
                    for app in valores.app_packages
                )
                minutos_extra = sum(recompensas.get(dia.logical_day, []))
                limite_efectivo = (valores.base_minutes + minutos_extra) * 60

            del_dia = intervenciones_por_dia.get(dia.logical_day, [])
            recibida = False
            ambigua = False
            for intervencion in del_dia:
                clara = (
                    intervencion.has_presented_delivery
                    or intervencion.has_interaction_event
                    or intervencion.has_any_pause
                    or intervencion.state != "PENDING"
                )
                if clara:
                    recibida = True
                elif (
                    intervencion.has_any_delivery
                    and intervencion.has_failed_delivery
                    and not intervencion.has_unknown_delivery
                    and not intervencion.has_presented_delivery
                ):
                    continue
                else:
                    ambigua = True
            pausa_cumplida = bool(
                completadas_por_dia.get(dia.logical_day, set())
                & {intervencion.id for intervencion in del_dia}
            )
            estados.append(evaluar_dia(DayEvidence(
                logical_day=dia.logical_day,
                ends_at=dia.ends_at,
                closed=True,
                day_verifiable=True,
                limit_configured=limite_configurado,
                coverage_complete=cobertura_ok,
                usage_seconds=uso,
                effective_limit_seconds=limite_efectivo,
                received_intervention=recibida,
                ambiguous_intervention=ambigua,
                completed_proposed_pause=pausa_cumplida,
            )))
        return estados
