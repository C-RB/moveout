"""Cálculo puro de promedios semanales por aplicación (#27, RF-17, RNF-15).

Reutiliza `uso_en_intervalo` de ADR-0004 para atribuir el consumo por paquete y día
lógico, conserva fracciones exactas hasta la media y redondea una sola vez al
centésimo con empate al par (DEC-027-001, DEC-027-006 y DEC-027-010).
"""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from fractions import Fraction
from typing import Iterable, Literal

from app.modules.usage.domain.entities import CoverageEvent, EventoUso
from app.modules.usage.domain.evaluacion import uso_en_intervalo

Cobertura = Literal["COMPLETE", "PARTIAL", "UNKNOWN"]
DIAS_VENTANA = 7


@dataclass(frozen=True)
class DiaVentana:
    inicio: datetime
    fin: datetime


@dataclass(frozen=True)
class PromedioAplicacion:
    app_package: str
    average_daily_seconds: Decimal
    observed_days: int
    coverage: Cobertura


@dataclass(frozen=True)
class ResultadoPromedios:
    desde: datetime
    hasta: datetime
    apps: tuple[PromedioAplicacion, ...]


def redondear_a_centesimos(valor: Fraction) -> Decimal:
    """Redondea al centésimo más cercano; los empates van al par."""
    centesimos = round(valor * 100)
    return Decimal(centesimos).scaleb(-2)


def promedio_diario(total: Fraction, dias_observados: int) -> Decimal:
    """Media sobre los días observados; sin observaciones publica el marcador numérico 0."""
    if dias_observados == 0:
        return Decimal(0)
    return redondear_a_centesimos(total / dias_observados)


def solapa(inicio: datetime, fin: datetime, otro_inicio: datetime, otro_fin: datetime) -> bool:
    return otro_inicio < fin and otro_fin > inicio


def solapa_ventana(inicio: datetime, fin: datetime, dias: Iterable[DiaVentana]) -> bool:
    return any(solapa(dia.inicio, dia.fin, inicio, fin) for dia in dias)


def cobertura_del_dia(
    dia: DiaVentana, coberturas: Iterable[CoverageEvent],
) -> bool:
    """Un día solo se observa con cobertura AVAILABLE continua en todo el día y sin UNAVAILABLE."""
    disponibles: list[tuple[datetime, datetime]] = []
    for cobertura in coberturas:
        if not solapa(dia.inicio, dia.fin, cobertura.interval_start, cobertura.interval_end):
            continue
        if cobertura.monitoring == "UNAVAILABLE":
            return False
        if cobertura.monitoring != "AVAILABLE":
            return False
        disponibles.append((
            max(dia.inicio, cobertura.interval_start),
            min(dia.fin, cobertura.interval_end),
        ))
    if not disponibles:
        return False
    disponibles.sort(key=lambda par: (par[0], par[1]))
    cubierto_hasta = dia.inicio
    for inicio, fin in disponibles:
        if inicio > cubierto_hasta:
            return False
        if fin > cubierto_hasta:
            cubierto_hasta = fin
        if cubierto_hasta >= dia.fin:
            return True
    return cubierto_hasta >= dia.fin


def clasificar_cobertura(dias_observados: int, hay_cobertura: bool) -> Cobertura:
    if dias_observados == DIAS_VENTANA:
        return "COMPLETE"
    if not hay_cobertura:
        return "UNKNOWN"
    return "PARTIAL"


def paquetes_con_evidencia(
    sesiones: Iterable[EventoUso],
    coberturas: Iterable[CoverageEvent],
    dias: list[DiaVentana],
) -> set[str]:
    """Unión de paquetes con uso o cobertura en los días completos seleccionados.

    Solo las sesiones de duración positiva evidencian presencia por solapamiento
    (DEC-027-004 y DEC-027-006).
    """
    paquetes = {
        sesion.app_package
        for sesion in sesiones
        if sesion.session_ended_at > sesion.session_started_at
        and solapa_ventana(sesion.session_started_at, sesion.session_ended_at, dias)
    }
    paquetes.update(
        cobertura.app_package
        for cobertura in coberturas
        if cobertura.interval_end > cobertura.interval_start
        and solapa_ventana(cobertura.interval_start, cobertura.interval_end, dias)
    )
    return paquetes


def calcular_promedios(
    paquetes: Iterable[str],
    dias: list[DiaVentana],
    sesiones: Iterable[EventoUso],
    coberturas: Iterable[CoverageEvent],
) -> list[PromedioAplicacion]:
    sesiones_por_paquete: dict[str, list[EventoUso]] = {}
    for sesion in sesiones:
        if sesion.session_ended_at > sesion.session_started_at:
            sesiones_por_paquete.setdefault(sesion.app_package, []).append(sesion)
    coberturas_por_paquete: dict[str, list[CoverageEvent]] = {}
    for cobertura in coberturas:
        if cobertura.interval_end > cobertura.interval_start and solapa_ventana(
            cobertura.interval_start, cobertura.interval_end, dias,
        ):
            coberturas_por_paquete.setdefault(cobertura.app_package, []).append(cobertura)

    resultados: list[PromedioAplicacion] = []
    for paquete in paquetes:
        propias = sesiones_por_paquete.get(paquete, [])
        coberturas_paquete = coberturas_por_paquete.get(paquete, [])
        total = Fraction(0)
        dias_observados = 0
        for dia in dias:
            if not cobertura_del_dia(dia, coberturas_paquete):
                continue
            dias_observados += 1
            uso, _ = uso_en_intervalo(propias, dia.inicio, dia.fin)
            total += uso
        promedio = promedio_diario(total, dias_observados)
        cobertura = clasificar_cobertura(dias_observados, bool(coberturas_paquete))
        resultados.append(PromedioAplicacion(
            app_package=paquete,
            average_daily_seconds=promedio,
            observed_days=dias_observados,
            coverage=cobertura,
        ))
    resultados.sort(key=lambda fila: (-fila.average_daily_seconds, fila.app_package))
    return resultados
