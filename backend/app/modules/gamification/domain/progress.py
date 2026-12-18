"""Reglas puras de racha y perdón a partir de días lógicos cerrados (#44, RF-33 y RF-34)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from app.modules.gamification.domain.challenges import DayState

DIAS_PARA_PERDON = 7


@dataclass(frozen=True)
class EstadoRacha:
    current_streak_days: int
    best_streak_days: int
    forgiveness_available: bool
    consecutive_compliant_days_since_forgiveness: int


def calcular_racha(dias: Iterable[DayState]) -> EstadoRacha:
    """Aplica DEC-044-001 y DEC-044-004 sobre días cerrados en orden lógico.

    Un día ``INSUFICIENTE`` corta la continuidad acreditable y oculta un perdón
    que ya no puede sostenerse, sin borrar la mejor racha demostrada ni simular
    un consumo. El día ``ABIERTO`` queda fuera del cálculo.
    """
    actual = 0
    mejor = 0
    perdon_disponible = False
    consecutivos = 0

    for dia in sorted(dias, key=lambda estado: estado.logical_day):
        if dia.status == "CUMPLIDO":
            actual += 1
            consecutivos += 1
            mejor = max(mejor, actual)
            if consecutivos >= DIAS_PARA_PERDON:
                perdon_disponible = True
        elif dia.status == "NO_CUMPLIDO":
            if perdon_disponible:
                perdon_disponible = False
                consecutivos = 0
            else:
                actual = 0
                consecutivos = 0
        elif dia.status == "INSUFICIENTE":
            actual = 0
            consecutivos = 0
            perdon_disponible = False

    return EstadoRacha(
        current_streak_days=actual,
        best_streak_days=mejor,
        forgiveness_available=perdon_disponible,
        consecutive_compliant_days_since_forgiveness=consecutivos,
    )
