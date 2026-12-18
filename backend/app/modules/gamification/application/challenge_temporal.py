"""Resolución temporal de semanas lógicas y configuración efectiva verificable (#45, RNF-15).

Reutiliza la semántica de vigencia de #25/#27 (`_zona_en`, `_limite_en`) y añade la
verificación de que los siete días de la semana formen un único intervalo comprobable.
No escribe en la base: solo lee la instantánea de configuración recibida.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.modules.accounts.domain.entities import PendingTimeZone, UserConfiguration
from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues
from app.modules.daily_limit.domain.rules import DEFAULT_TIME_ZONE, DEFAULT_VALUES
from app.shared.logical_day import Day, calcular_dia_logico, dia_logico_de_fecha

logger = logging.getLogger(__name__)

MICROSEGUNDO = timedelta(microseconds=1)
MOTIVO_PERIODO = "periodo_semanal_no_verificable"


class PeriodoNoVerificable(Exception):
    def __init__(self, motivo: str = MOTIVO_PERIODO):
        super().__init__(motivo)
        self.motivo = motivo


@dataclass(frozen=True)
class WeekPeriod:
    week_start: date
    start: datetime
    end: datetime
    time_zone: str
    days: tuple[Day, ...]

    def day_at(self, instante: datetime) -> Day | None:
        for dia in self.days:
            if dia.starts_at <= instante < dia.ends_at:
                return dia
        return None


class ConfiguracionTemporal:
    def __init__(
        self,
        configuracion: UserConfiguration | None,
        zona_pendiente: PendingTimeZone | None,
        limite: DailyLimit | None,
    ):
        self._configuracion = configuracion
        self._zona_pendiente = zona_pendiente
        self._limite = limite
        self._puntos = self._puntos_de_cambio()

    @property
    def limite_bruto(self) -> DailyLimit | None:
        return self._limite

    def candidatos_frontera(self) -> list[tuple[str, time]]:
        """Combinaciones de zona y reinicio que podrían explicar una frontera histórica."""
        return sorted(self._candidatos())

    def _puntos_de_cambio(self) -> list[datetime]:
        puntos: set[datetime] = set()
        if self._configuracion is not None:
            if self._configuracion.zone_effective_from is not None:
                puntos.add(self._configuracion.zone_effective_from)
            if self._configuracion.updated_at is not None:
                puntos.add(self._configuracion.updated_at)
        if self._zona_pendiente is not None:
            puntos.add(self._zona_pendiente.effective_from)
        if self._limite is not None:
            if self._limite.effective_from is not None:
                puntos.add(self._limite.effective_from)
            if self._limite.updated_at is not None:
                puntos.add(self._limite.updated_at)
            if self._limite.pending is not None:
                puntos.add(self._limite.pending.effective_from)
        return sorted(puntos)

    def zona_en(self, instante: datetime) -> tuple[str, bool]:
        if self._zona_pendiente is not None and self._zona_pendiente.effective_from <= instante:
            return self._zona_pendiente.time_zone, True
        if self._configuracion is None:
            return DEFAULT_TIME_ZONE, True
        if self._configuracion.zone_effective_from is not None:
            return self._configuracion.time_zone, instante >= self._configuracion.zone_effective_from
        if self._configuracion.version > 2 and self._configuracion.updated_at is not None:
            return self._configuracion.time_zone, instante >= self._configuracion.updated_at
        return self._configuracion.time_zone, True

    def limite_en(self, instante: datetime) -> tuple[DailyLimitValues, bool]:
        """Límite estricto vigente; una pendiente con vigencia explícita es verificable."""
        valores = self._valores_limite_en(instante)
        limite = self._limite
        if limite is None:
            return DEFAULT_VALUES, False
        if limite.pending is not None and limite.pending.effective_from <= instante:
            return valores, True
        if limite.effective_from is not None:
            return valores, instante >= limite.effective_from
        if limite.version == 1 and limite.updated_at and instante < limite.updated_at:
            return DEFAULT_VALUES, False
        anterior_a_edicion = limite.updated_at is not None and instante < limite.updated_at
        return valores, not (
            anterior_a_edicion and (limite.version > 2 or limite.pending is None)
        )

    def _valores_limite_en(self, instante: datetime) -> DailyLimitValues:
        limite = self._limite
        if limite is None:
            return DEFAULT_VALUES
        if limite.pending is not None and limite.pending.effective_from <= instante:
            return limite.pending.values
        return limite.values

    def reinicio_en(self, instante: datetime) -> tuple[time, bool]:
        """Hora de reinicio para fronteras de semana; antes de la primera fila rige 00:00."""
        limite = self._limite
        if limite is None:
            return time(0, 0), True
        if limite.pending is not None and limite.pending.effective_from <= instante:
            return limite.pending.values.reset_time, True
        if limite.effective_from is not None:
            return limite.values.reset_time, instante >= limite.effective_from
        if limite.version == 1 and limite.updated_at and instante < limite.updated_at:
            return time(0, 0), True
        anterior_a_edicion = limite.updated_at is not None and instante < limite.updated_at
        return limite.values.reset_time, not (
            anterior_a_edicion and (limite.version > 2 or limite.pending is None)
        )

    def frontera_en(self, instante: datetime) -> tuple[str, time, bool]:
        zona, zona_ok = self.zona_en(instante)
        reinicio, reinicio_ok = self.reinicio_en(instante)
        return zona, reinicio, zona_ok and reinicio_ok

    def _candidatos(self) -> set[tuple[str, time]]:
        candidatos: set[tuple[str, time]] = {(DEFAULT_TIME_ZONE, time(0, 0))}
        if self._configuracion is not None:
            candidatos.add((self._configuracion.time_zone, DEFAULT_VALUES.reset_time))
        if self._zona_pendiente is not None:
            candidatos.add((self._zona_pendiente.time_zone, DEFAULT_VALUES.reset_time))
        if self._limite is not None:
            candidatos.add((DEFAULT_TIME_ZONE, self._limite.values.reset_time))
            if self._limite.pending is not None:
                candidatos.add((DEFAULT_TIME_ZONE, self._limite.pending.values.reset_time))
        if self._configuracion is not None and self._limite is not None:
            candidatos.add((self._configuracion.time_zone, self._limite.values.reset_time))
            if self._limite.pending is not None:
                candidatos.add((self._configuracion.time_zone, self._limite.pending.values.reset_time))
        if self._zona_pendiente is not None and self._limite is not None:
            candidatos.add((self._zona_pendiente.time_zone, self._limite.values.reset_time))
            if self._limite.pending is not None:
                candidatos.add((self._zona_pendiente.time_zone, self._limite.pending.values.reset_time))
        return candidatos

    def _dia_constante(self, fecha: date, zona: str, reinicio: time) -> Day | None:
        try:
            dia = dia_logico_de_fecha(fecha, zona, reinicio)
        except (OverflowError, ValueError, KeyError):
            return None
        esperado = (zona, reinicio, True)
        if self.frontera_en(dia.starts_at) != esperado:
            return None
        if self.frontera_en(dia.ends_at - MICROSEGUNDO) != esperado:
            return None
        for punto in self._puntos:
            if dia.starts_at < punto < dia.ends_at:
                if self.frontera_en(punto - MICROSEGUNDO) != esperado:
                    return None
                if self.frontera_en(punto) != esperado:
                    return None
        return dia

    def resolver_dia(self, fecha: date) -> Day | None:
        for zona, reinicio in sorted(self._candidatos()):
            dia = self._dia_constante(fecha, zona, reinicio)
            if dia is not None:
                return dia
        return None

    def resolver_semana(self, week_start: date) -> WeekPeriod:
        if week_start.weekday() != 0:
            raise ValueError("La semana debe comenzar en lunes")
        dias: list[Day] = []
        for offset in range(7):
            dia = self.resolver_dia(week_start + timedelta(days=offset))
            if dia is None:
                logger.error(
                    "Semana lógica no verificable",
                    extra={"motivo_operativo": MOTIVO_PERIODO},
                )
                raise PeriodoNoVerificable()
            dias.append(dia)
        for anterior, siguiente in zip(dias, dias[1:]):
            if anterior.ends_at != siguiente.starts_at:
                logger.error(
                    "Semana lógica discontinua",
                    extra={"motivo_operativo": MOTIVO_PERIODO},
                )
                raise PeriodoNoVerificable("pertenencia_semanal_discontinua")
        inicio = dias[0].starts_at
        fin = dias[-1].ends_at
        zona_inicio, reinicio_inicio, ok_inicio = self.frontera_en(inicio)
        if not ok_inicio:
            raise PeriodoNoVerificable()
        try:
            apertura = dia_logico_de_fecha(week_start, zona_inicio, reinicio_inicio)
        except (OverflowError, ValueError, KeyError):
            raise PeriodoNoVerificable() from None
        if apertura.starts_at != inicio:
            raise PeriodoNoVerificable("pertenencia_semanal_discontinua")
        zona_fin, reinicio_fin, ok_fin = self.frontera_en(fin)
        if not ok_fin:
            raise PeriodoNoVerificable()
        try:
            cierre = dia_logico_de_fecha(week_start + timedelta(days=7), zona_fin, reinicio_fin)
        except (OverflowError, ValueError, KeyError):
            raise PeriodoNoVerificable() from None
        if cierre.starts_at != fin:
            raise PeriodoNoVerificable("pertenencia_semanal_discontinua")
        return WeekPeriod(
            week_start=week_start,
            start=inicio,
            end=fin,
            time_zone=dias[0].time_zone,
            days=tuple(dias),
        )

    def dia_actual(self, ahora: datetime) -> Day:
        zona, reinicio, ok = self.frontera_en(ahora)
        if not ok:
            raise PeriodoNoVerificable()
        try:
            return calcular_dia_logico(ahora, zona, reinicio)
        except (OverflowError, ValueError, KeyError):
            raise PeriodoNoVerificable() from None

    def semana_actual(self, ahora: datetime) -> date:
        dia = self.dia_actual(ahora)
        return dia.logical_day - timedelta(days=dia.logical_day.weekday())

    def limite_estricto_dia(self, dia: Day) -> tuple[DailyLimitValues, bool]:
        """Valores del límite verificables y constantes durante todo el día lógico."""
        if self._limite is None:
            return DEFAULT_VALUES, False
        valores_inicio, ok_inicio = self.limite_en(dia.starts_at)
        if not ok_inicio:
            return DEFAULT_VALUES, False
        valores_fin, ok_fin = self.limite_en(dia.ends_at - MICROSEGUNDO)
        if not ok_fin or valores_fin != valores_inicio:
            return DEFAULT_VALUES, False
        for punto in self._puntos:
            if dia.starts_at < punto < dia.ends_at:
                antes, ok_antes = self.limite_en(punto - MICROSEGUNDO)
                despues, ok_despues = self.limite_en(punto)
                if (
                    not ok_antes or not ok_despues
                    or antes != valores_inicio or despues != valores_inicio
                ):
                    return DEFAULT_VALUES, False
        return valores_inicio, True
