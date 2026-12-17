from datetime import datetime, time

from app.shared.logical_day import calcular_dia_logico


def calcular_proximo_reinicio(ahora: datetime, nombre_zona: str, hora_reinicio: time) -> datetime:
    """Usa la misma frontera diaria que las reglas y la sincronización."""
    return calcular_dia_logico(ahora, nombre_zona, hora_reinicio).ends_at
