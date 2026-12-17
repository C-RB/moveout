import uuid
from dataclasses import dataclass
from datetime import date, datetime

DESENLACES_FINALES = ("COMPLETED", "ABANDONED", "CANCELLED")
OBSERVACIONES_PARA_ADAPTAR = 5
UMBRAL_SUBIR = 0.8
UMBRAL_BAJAR = 0.5


@dataclass(frozen=True)
class ResultadoPausa:
    event_id: uuid.UUID
    pausa_id: uuid.UUID
    occurred_at: datetime
    metodo: str
    desenlace: str
    repeticiones_contadas: int
    series_completadas: int
    segundos_activos: int
    actividad_cumplida: bool

    @property
    def termina_la_pausa(self) -> bool:
        # Un fallo técnico no la termina: la persona puede reintentar.
        return self.desenlace in DESENLACES_FINALES


@dataclass(frozen=True)
class ResultadoGuardado:
    resultado: ResultadoPausa
    received_at: datetime


@dataclass(frozen=True)
class CupoHoy:
    dia_logico: date
    habilitado: bool
    concesiones_restantes: int


@dataclass(frozen=True)
class Adaptacion:
    observations: int
    compliance_rate: float | None
    decision: str  # INCREASE | MAINTAIN | DECREASE
    reason: str


def adaptar(desenlaces: list[str]) -> Adaptacion:
    """Recibe los desenlaces finales más recientes del ejercicio, sin fallos técnicos."""
    observaciones = len(desenlaces)
    if observaciones == 0:
        return Adaptacion(0, None, "MAINTAIN", "Aún no hay pausas para evaluar")
    tasa = desenlaces.count("COMPLETED") / observaciones
    if observaciones < OBSERVACIONES_PARA_ADAPTAR:
        return Adaptacion(observaciones, tasa, "MAINTAIN", "Aún no hay suficientes pausas para adaptar")
    if tasa >= UMBRAL_SUBIR:
        return Adaptacion(observaciones, tasa, "INCREASE", "Cumplimiento suficiente")
    if tasa < UMBRAL_BAJAR:
        return Adaptacion(observaciones, tasa, "DECREASE", "Cumplimiento bajo")
    return Adaptacion(observaciones, tasa, "MAINTAIN", "Cumplimiento intermedio")
