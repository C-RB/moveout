"""Sorteo de la ruleta (#39, ADR-0001). Es puro: recibe el número ya sorteado.

Hay 300 resultados equiprobables: 6 son el premio raro TIME_PRIZE (2 %) y 49 corresponden a cada
uno de los seis tipos de pausa (16⅓ % cada uno). La distribución es la misma en los tres giros;
el tercero solo duplica el resultado (+5 → +10).
"""
from dataclasses import dataclass

DRAW_SIZE = 300
PRIZE_SLOTS = 6
SLOTS_PER_PAUSE_TYPE = 49
PRIZE_PROBABILITY = PRIZE_SLOTS / DRAW_SIZE  # 0.02, fijo según el contrato

ACTIVITY = "ACTIVITY"
TIME_PRIZE = "TIME_PRIZE"
PAUSE_TYPES = (
    "ESTIRAMIENTO_RAPIDO",
    "RESET_POSTURA",
    "PAUSA_OCULAR",
    "CAMINAR_UNOS_PASOS",
    "BAJO_IMPACTO",
    "EJERCICIOS_CORTOS",
)

MAX_SPINS = 3
PRIZE_MINUTES = 5

assert PRIZE_SLOTS + SLOTS_PER_PAUSE_TYPE * len(PAUSE_TYPES) == DRAW_SIZE


@dataclass(frozen=True)
class Draw:
    index: int  # 1..3
    multiplier: int  # 2 solo en el tercer giro
    outcome: str
    pause_type: str | None  # solo en ACTIVITY
    minutes: int | None  # solo en TIME_PRIZE


def multiplier_for(index: int) -> int:
    if not 1 <= index <= MAX_SPINS:
        raise ValueError(f"El índice de giro debe estar entre 1 y {MAX_SPINS}")
    return 2 if index == MAX_SPINS else 1


def draw(index: int, value: int) -> Draw:
    """`value` debe salir de un sorteo uniforme entre 0 y 299 (secrets.randbelow(300))."""
    if not 0 <= value < DRAW_SIZE:
        raise ValueError(f"El valor sorteado debe estar entre 0 y {DRAW_SIZE - 1}")
    multiplier = multiplier_for(index)
    if value < PRIZE_SLOTS:
        return Draw(index, multiplier, TIME_PRIZE, None, PRIZE_MINUTES * multiplier)
    pause_type = PAUSE_TYPES[(value - PRIZE_SLOTS) // SLOTS_PER_PAUSE_TYPE]
    return Draw(index, multiplier, ACTIVITY, pause_type, None)
