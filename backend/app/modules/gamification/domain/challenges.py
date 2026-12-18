"""Reglas puras de los desafíos semanales (#45, RF-35 y RNF-15).

El dominio no consulta la base ni el reloj: recibe hechos confirmados ya atribuidos
al periodo y devuelve el avance acreditable, la finalización y sus detalles.
"""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Iterable, Literal, Sequence
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class ChallengeDefinition:
    code: str
    name: str
    condition: str
    meta: int


# Catálogo canónico de DEC-045-002. La migración 0013 siembra exactamente estos valores.
CATALOGO_CANONICO: tuple[ChallengeDefinition, ...] = tuple(sorted((
    ChallengeDefinition(
        code="HIDRA_SCROLL",
        name="La Hidra del Scroll",
        condition=(
            "Superar 3 impulsos de uso durante la semana, uno en la mañana, uno en la tarde y "
            "uno en la noche. Un impulso se supera al completar una pausa vinculada a la "
            "intervención."
        ),
        meta=3,
    ),
    ChallengeDefinition(
        code="SEMANA_EN_MOVIMIENTO",
        name="Semana en movimiento",
        condition="Completar 5 pausas activas durante la semana en al menos 3 días distintos.",
        meta=5,
    ),
    ChallengeDefinition(
        code="SIN_APLAZAR",
        name="Sin aplazar",
        condition="Completar 3 pausas propuestas por intervenciones que no se hayan aplazado.",
        meta=3,
    ),
    ChallengeDefinition(
        code="VARIEDAD_EN_MOVIMIENTO",
        name="Variedad en movimiento",
        condition=(
            "Completar durante la semana pausas de al menos 3 tipos distintos de la ruleta."
        ),
        meta=3,
    ),
    ChallengeDefinition(
        code="OBJETIVO_CONSCIENTE",
        name="Objetivo consciente",
        condition="Cumplir el objetivo diario de bienestar en al menos 4 días de la semana.",
        meta=4,
    ),
), key=lambda definicion: definicion.code))

FRANJA_MANANA = "MANANA"
FRANJA_TARDE = "TARDE"
FRANJA_NOCHE = "NOCHE"
FRANJAS_REQUERIDAS = frozenset({FRANJA_MANANA, FRANJA_TARDE, FRANJA_NOCHE})


@dataclass(frozen=True)
class PauseFact:
    """Resultado confirmado de una pausa, ya atribuido al periodo solicitado."""

    pause_id: uuid.UUID
    result_id: uuid.UUID
    occurred_at: datetime
    logical_day: date | None
    franja: str | None
    intervention_id: uuid.UUID | None
    pause_type: str
    spin_id: uuid.UUID | None
    spin_type: str | None
    spin_valid: bool
    intervention_postponed: bool
    temporal_verified: bool = True


@dataclass(frozen=True)
class DayEvidence:
    """Evidencia verificable de un día lógico para Objetivo consciente."""

    logical_day: date
    ends_at: datetime
    closed: bool
    day_verifiable: bool
    limit_configured: bool
    coverage_complete: bool
    usage_seconds: object | None
    effective_limit_seconds: int | None
    received_intervention: bool
    ambiguous_intervention: bool
    completed_proposed_pause: bool


@dataclass(frozen=True)
class DayState:
    logical_day: date
    ends_at: datetime
    status: Literal["CUMPLIDO", "NO_CUMPLIDO", "INSUFICIENTE", "ABIERTO"]


@dataclass(frozen=True)
class ChallengeEvaluation:
    current: int
    target: int
    completed: bool
    completed_at: datetime | None
    details: dict
    historial_incompleto: bool
    max_acreditable: int | None = None
    estados_dias: tuple[DayState, ...] = ()


@dataclass(frozen=True)
class ResolvedChallenge:
    """Resultado común para persistir en #45 y responder en el perfil (DEC-045-012/019)."""

    current: int
    completed: bool
    completed_at: datetime | None


def seleccionar_codigo_desafio(
    user_id: uuid.UUID,
    week_start: date,
    definiciones: Sequence[ChallengeDefinition],
    codigo_semana_anterior: str | None = None,
) -> str:
    """Selección determinista de DEC-045-014: SHA-256 de usuario y lunes lógico."""
    if not definiciones:
        raise ValueError("El catálogo de desafíos está vacío")
    catalogo = sorted(definiciones, key=lambda definicion: definicion.code)
    candidatos = list(catalogo)
    if codigo_semana_anterior is not None and len(candidatos) > 1:
        sin_anterior = [d for d in candidatos if d.code != codigo_semana_anterior]
        if sin_anterior:
            candidatos = sin_anterior
    material = f"{user_id}:{week_start.isoformat()}".encode("ascii")
    indice = int.from_bytes(hashlib.sha256(material).digest(), "big") % len(candidatos)
    return candidatos[indice].code


def franja_de(instante: datetime, time_zone: str) -> str:
    """Franjas locales de DEC-045-006: mañana [06,12), tarde [12,18), noche [18,24)∪[00,06)."""
    hora_local = instante.astimezone(ZoneInfo(time_zone)).time()
    if time(6, 0) <= hora_local < time(12, 0):
        return FRANJA_MANANA
    if time(12, 0) <= hora_local < time(18, 0):
        return FRANJA_TARDE
    return FRANJA_NOCHE


def _pausas_unicas(pausas: Iterable[PauseFact]) -> list[PauseFact]:
    """Una pausa cuenta una sola vez, por su primer resultado confirmado."""
    elegidas: dict[uuid.UUID, PauseFact] = {}
    for pausa in sorted(pausas, key=lambda p: (p.occurred_at, p.result_id, p.pause_id)):
        if pausa.pause_id not in elegidas:
            elegidas[pausa.pause_id] = pausa
    return sorted(elegidas.values(), key=lambda p: (p.occurred_at, p.result_id, p.pause_id))


def _resultado(
    *, current: int, target: int, completed: bool, completed_at: datetime | None,
    details: dict, historial_incompleto: bool, max_acreditable: int | None = None,
    estados_dias: tuple[DayState, ...] = (),
) -> ChallengeEvaluation:
    current_cap = max(0, min(current, target))
    return ChallengeEvaluation(
        current=current_cap,
        target=target,
        completed=completed,
        completed_at=completed_at if completed else None,
        details={**details, "historial_incompleto": historial_incompleto},
        historial_incompleto=historial_incompleto,
        max_acreditable=(
            max(0, min(max_acreditable, target)) if max_acreditable is not None else current_cap
        ),
        estados_dias=estados_dias,
    )


def evaluar_hidra_scroll(pausas: Iterable[PauseFact], target: int = 3) -> ChallengeEvaluation:
    """Un impulso por intervención, acreditado por su primera pausa propuesta completada."""
    propuestas = [p for p in pausas if p.intervention_id is not None]
    incompleto = any(not pausa.temporal_verified for pausa in propuestas)
    intervenciones_incompletas = {
        pausa.intervention_id for pausa in propuestas if not pausa.temporal_verified
    }
    por_intervencion: dict[uuid.UUID, PauseFact] = {}
    for pausa in sorted(propuestas, key=lambda p: (p.occurred_at, p.result_id, p.pause_id)):
        if not pausa.temporal_verified or pausa.franja is None:
            continue
        por_intervencion.setdefault(pausa.intervention_id, pausa)
    impulsos = sorted(
        por_intervencion.values(), key=lambda p: (p.occurred_at, p.result_id, p.pause_id),
    )
    franjas: set[str] = set()
    completado_en: datetime | None = None
    for pausa in impulsos:
        franjas.add(pausa.franja)
        if completado_en is None and len(franjas) >= target and FRANJAS_REQUERIDAS <= franjas:
            completado_en = pausa.occurred_at
    completed = len(franjas) >= target and FRANJAS_REQUERIDAS <= franjas
    return _resultado(
        current=len(franjas),
        target=target,
        completed=completed,
        completed_at=completado_en,
        details={
            "manana": FRANJA_MANANA in franjas,
            "tarde": FRANJA_TARDE in franjas,
            "noche": FRANJA_NOCHE in franjas,
        },
        historial_incompleto=incompleto,
        max_acreditable=min(target, len(franjas) + len(intervenciones_incompletas)),
    )


def evaluar_semana_en_movimiento(
    pausas: Iterable[PauseFact], target: int = 5, dias_minimos: int = 3,
) -> ChallengeEvaluation:
    """Pausas activas completadas de cualquier origen, en al menos tres días distintos."""
    unicas = _pausas_unicas(pausas)
    incompletas = [
        p for p in unicas if not p.temporal_verified or p.logical_day is None
    ]
    incompleto = bool(incompletas)
    validas = [p for p in unicas if p.temporal_verified and p.logical_day is not None]
    dias: set[date] = set()
    completado_en: datetime | None = None
    for indice, pausa in enumerate(validas, start=1):
        dias.add(pausa.logical_day)
        if completado_en is None and indice >= target and len(dias) >= dias_minimos:
            completado_en = pausa.occurred_at
    completed = len(validas) >= target and len(dias) >= dias_minimos
    return _resultado(
        current=len(validas),
        target=target,
        completed=completed,
        completed_at=completado_en,
        details={"pausas_completadas": len(validas), "dias_distintos": len(dias)},
        historial_incompleto=incompleto,
        max_acreditable=min(target, len(validas) + len(incompletas)),
    )


def evaluar_sin_aplazar(pausas: Iterable[PauseFact], target: int = 3) -> ChallengeEvaluation:
    """Pausas propuestas por intervenciones sin aplazamientos acreditados."""
    unicas = _pausas_unicas(pausas)
    propuestas = [p for p in unicas if p.intervention_id is not None]
    incompletas = [p for p in propuestas if not p.temporal_verified]
    incompleto = bool(incompletas)
    validas = [
        p for p in propuestas
        if p.temporal_verified and not p.intervention_postponed
    ]
    completado_en = validas[target - 1].occurred_at if len(validas) >= target else None
    return _resultado(
        current=len(validas),
        target=target,
        completed=len(validas) >= target,
        completed_at=completado_en,
        details={"pausas_validas": len(validas)},
        historial_incompleto=incompleto,
        max_acreditable=min(target, len(validas) + len(incompletas)),
    )


def evaluar_variedad_en_movimiento(
    pausas: Iterable[PauseFact], target: int = 3,
) -> ChallengeEvaluation:
    """Tipos distintos de la ruleta en pausas completadas desde giros ACTIVITY válidos."""
    unicas = _pausas_unicas(pausas)
    de_ruleta = [p for p in unicas if p.spin_id is not None and p.spin_valid]
    incompletas = [p for p in de_ruleta if not p.temporal_verified]
    incompleto = bool(incompletas)
    validas = [p for p in de_ruleta if p.temporal_verified and p.spin_type]
    tipos: set[str] = set()
    completado_en: datetime | None = None
    for pausa in validas:
        tipos.add(pausa.spin_type)
        if completado_en is None and len(tipos) >= target:
            completado_en = pausa.occurred_at
    return _resultado(
        current=len(tipos),
        target=target,
        completed=len(tipos) >= target,
        completed_at=completado_en,
        details={"tipos_distintos": len(tipos), "tipos": sorted(tipos)},
        historial_incompleto=incompleto,
        max_acreditable=min(target, len(tipos) + len(incompletas)),
    )


def evaluar_dia(evidencia: DayEvidence) -> DayState:
    """Clasifica un día lógico cerrado según RF-33 y DEC-045-011."""
    if not evidencia.closed:
        return DayState(evidencia.logical_day, evidencia.ends_at, "ABIERTO")
    if (
        not evidencia.day_verifiable
        or not evidencia.limit_configured
        or evidencia.usage_seconds is None
        or evidencia.effective_limit_seconds is None
    ):
        return DayState(evidencia.logical_day, evidencia.ends_at, "INSUFICIENTE")
    # La evidencia confirmada disponible puede demostrar incumplimiento aunque falte cobertura.
    if evidencia.received_intervention and not evidencia.completed_proposed_pause:
        return DayState(evidencia.logical_day, evidencia.ends_at, "NO_CUMPLIDO")
    if evidencia.usage_seconds > evidencia.effective_limit_seconds:
        return DayState(evidencia.logical_day, evidencia.ends_at, "NO_CUMPLIDO")
    if not evidencia.coverage_complete:
        return DayState(evidencia.logical_day, evidencia.ends_at, "INSUFICIENTE")
    if evidencia.ambiguous_intervention and not evidencia.completed_proposed_pause:
        return DayState(evidencia.logical_day, evidencia.ends_at, "INSUFICIENTE")
    return DayState(evidencia.logical_day, evidencia.ends_at, "CUMPLIDO")


def evaluar_objetivo_consciente(
    dias: Iterable[DayState], target: int = 4,
) -> ChallengeEvaluation:
    """Cuatro días lógicos cerrados con cumplimiento verificable; nunca declara días inciertos."""
    ordenados = sorted(dias, key=lambda dia: dia.logical_day)
    cumplidos = [dia for dia in ordenados if dia.status == "CUMPLIDO"]
    insuficientes = [dia for dia in ordenados if dia.status == "INSUFICIENTE"]
    incumplidos = [dia for dia in ordenados if dia.status == "NO_CUMPLIDO"]
    completado_en: datetime | None = None
    if len(cumplidos) >= target:
        completado_en = cumplidos[target - 1].ends_at
    return _resultado(
        current=len(cumplidos),
        target=target,
        completed=len(cumplidos) >= target,
        completed_at=completado_en,
        details={
            "dias_cumplidos": len(cumplidos),
            "fechas_cumplidas": [dia.logical_day.isoformat() for dia in cumplidos],
            "dias_incumplidos": [dia.logical_day.isoformat() for dia in incumplidos],
            "dias_sin_acreditar": [dia.logical_day.isoformat() for dia in insuficientes],
        },
        historial_incompleto=bool(insuficientes),
        max_acreditable=min(target, len(cumplidos) + len(insuficientes)),
        estados_dias=tuple(ordenados),
    )


def resolver_progreso(
    evaluacion: ChallengeEvaluation,
    *,
    current_previo: int,
    completed_previo: bool,
    completed_at_previo: datetime | None,
    target: int,
) -> ResolvedChallenge:
    """Criterio único para #45 y el perfil (DEC-045-012, 013 y 019).

    El avance expuesto es el confirmado actual. Una finalización previa solo se conserva si
    la evidencia confirmada no la contradice y el periodo aún admite la meta. Con evidencia
    completa la evaluación actual es autoritativa.
    """
    del current_previo  # El avance no se infla con valores persistidos ya no confirmados.
    current = max(0, min(evaluacion.current, target))
    if not evaluacion.historial_incompleto:
        return ResolvedChallenge(
            current=current,
            completed=evaluacion.completed,
            completed_at=evaluacion.completed_at if evaluacion.completed else None,
        )

    previa_compatible = False
    if completed_previo and completed_at_previo is not None:
        if evaluacion.estados_dias:
            dias_compatibles = sum(
                1 for dia in evaluacion.estados_dias
                if dia.ends_at <= completed_at_previo
                and dia.status in ("CUMPLIDO", "INSUFICIENTE")
            )
            previa_compatible = dias_compatibles >= target
        else:
            previa_compatible = (
                evaluacion.max_acreditable is not None
                and evaluacion.max_acreditable >= target
            )

    fechas: list[datetime] = []
    if evaluacion.completed and evaluacion.completed_at is not None:
        fechas.append(evaluacion.completed_at)
    if previa_compatible and completed_at_previo is not None:
        fechas.append(completed_at_previo)
    if fechas:
        return ResolvedChallenge(
            current=current,
            completed=True,
            completed_at=min(fechas),
        )
    return ResolvedChallenge(current=current, completed=False, completed_at=None)


def evaluar_desafio(
    definicion: ChallengeDefinition,
    pausas: Iterable[PauseFact],
    dias: Iterable[DayState] = (),
) -> ChallengeEvaluation:
    if definicion.code == "HIDRA_SCROLL":
        return evaluar_hidra_scroll(pausas, definicion.meta)
    if definicion.code == "SEMANA_EN_MOVIMIENTO":
        return evaluar_semana_en_movimiento(pausas, definicion.meta)
    if definicion.code == "SIN_APLAZAR":
        return evaluar_sin_aplazar(pausas, definicion.meta)
    if definicion.code == "VARIEDAD_EN_MOVIMIENTO":
        return evaluar_variedad_en_movimiento(pausas, definicion.meta)
    if definicion.code == "OBJETIVO_CONSCIENTE":
        return evaluar_objetivo_consciente(dias, definicion.meta)
    raise ValueError(f"Desafío desconocido: {definicion.code}")
