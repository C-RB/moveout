"""Día lógico del usuario (RNF-15): de un reinicio local al siguiente, en su zona horaria.

Lo usan el estado de reglas (#13), la sugerencia de límite (#14), la sincronización (#28) y la
ruleta (#40). Es puro: no consulta la base ni el reloj.

Las horas locales que el horario de verano salta o repite se resuelven igual que
`java.time.ZonedDateTime.of` en Android, para que ambos calculen la misma frontera:
- una hora inexistente se corre hacia adelante lo que dura el salto;
- una hora repetida toma su primera ocurrencia.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Day:
    logical_day: date
    starts_at: datetime  # UTC
    ends_at: datetime  # UTC, exclusivo
    time_zone: str
    reset_time: time


def _reinicio(fecha: date, zona: ZoneInfo, hora_reinicio: time) -> datetime:
    # fold=0 da exactamente las dos reglas del módulo al pasar a UTC.
    return datetime.combine(fecha, hora_reinicio, tzinfo=zona).astimezone(timezone.utc)


def dia_logico_de_fecha(fecha: date, time_zone: str, reset_time: time) -> Day:
    zona = ZoneInfo(time_zone)
    return Day(
        logical_day=fecha,
        starts_at=_reinicio(fecha, zona, reset_time),
        ends_at=_reinicio(fecha + timedelta(days=1), zona, reset_time),
        time_zone=time_zone,
        reset_time=reset_time,
    )


def calcular_dia_logico(instante: datetime, time_zone: str, reset_time: time) -> Day:
    """El día lógico que contiene `instante`, con starts_at <= instante < ends_at."""
    if instante.tzinfo is None:
        raise ValueError("El instante debe tener zona horaria")
    fecha = instante.astimezone(ZoneInfo(time_zone)).date()
    dia = dia_logico_de_fecha(fecha, time_zone, reset_time)
    # Antes del reinicio de hoy todavía corre el día lógico de ayer.
    while instante < dia.starts_at:
        dia = dia_logico_de_fecha(dia.logical_day - timedelta(days=1), time_zone, reset_time)
    return dia
