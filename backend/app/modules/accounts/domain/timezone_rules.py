from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def _resolver_hora_local(dia: date, hora: time, zona: ZoneInfo) -> datetime:
    """Resuelve horas DST ambiguas con fold=1 y salta horas locales inexistentes."""
    local = datetime.combine(dia, hora.replace(tzinfo=None))
    for _ in range(24 * 60 + 1):
        candidatos = [local.replace(tzinfo=zona, fold=0), local.replace(tzinfo=zona, fold=1)]
        validos = [
            candidato
            for candidato in candidatos
            if candidato.astimezone(timezone.utc).astimezone(zona).replace(tzinfo=None) == local
        ]
        if validos:
            return max(validos, key=lambda candidato: candidato.astimezone(timezone.utc))
        local += timedelta(minutes=1)
    raise ValueError("No se pudo resolver la hora de reinicio en la zona horaria")


def calcular_proximo_reinicio(ahora: datetime, nombre_zona: str, hora_reinicio: time) -> datetime:
    if ahora.tzinfo is None:
        raise ValueError("El instante actual debe incluir zona horaria")
    zona = ZoneInfo(nombre_zona)
    ahora_utc = ahora.astimezone(timezone.utc)
    fecha_local = ahora_utc.astimezone(zona).date()
    for desplazamiento in range(3):
        candidato = _resolver_hora_local(fecha_local + timedelta(days=desplazamiento), hora_reinicio, zona)
        instante = candidato.astimezone(timezone.utc)
        if instante > ahora_utc:
            return instante
    raise ValueError("No se pudo calcular el próximo reinicio diario")
