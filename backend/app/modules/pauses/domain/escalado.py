from dataclasses import replace

from app.modules.exercises.domain.entities import Configuration
from app.modules.exercises.domain.rules import MAX_ACTIVE_SECONDS, MAX_SETS, MIN_ACTIVE_SECONDS, MIN_SETS


def escalar_duracion(base: Configuration, factor: int) -> Configuration | None:
    """La misma pausa con exactamente `factor` veces la duración, o None si no hay forma segura.

    Conserva el descanso de la persona y ajusta primero el trabajo por serie; solo si no cabe
    prueba otro número de series.
    """
    if factor == 1:
        return base
    objetivo = base.estimated_duration_seconds * factor
    for series in sorted(range(MIN_SETS, MAX_SETS + 1), key=lambda n: (abs(n - base.sets), n)):
        trabajo, sobrante = divmod(objetivo - (series - 1) * base.rest_seconds, series)
        if sobrante == 0 and trabajo > 0:
            escalada = _con_trabajo(base, series, trabajo)
            if escalada is not None:
                return escalada
    return None


def _con_trabajo(base: Configuration, series: int, trabajo: int) -> Configuration | None:
    if base.active_seconds is not None:
        if MIN_ACTIVE_SECONDS <= trabajo <= MAX_ACTIVE_SECONDS:
            return replace(base, sets=series, active_seconds=trabajo)
        return None
    por_repeticion = base.seconds_per_rep
    if por_repeticion and trabajo % por_repeticion == 0:
        return replace(base, sets=series, repetitions=trabajo // por_repeticion)
    return None
