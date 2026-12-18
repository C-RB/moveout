import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol

from app.modules.accounts.domain.entities import PendingTimeZone, UserConfiguration
from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues
from app.modules.daily_limit.domain.rules import DEFAULT_TIME_ZONE, effective_values
from app.modules.usage.domain.entities import CoverageEvent, EventoUso
from app.modules.usage.domain.promedios_semanales import (
    DIAS_VENTANA,
    DiaVentana,
    ResultadoPromedios,
    calcular_promedios,
    paquetes_con_evidencia,
)
from app.shared.errors import ApiError
from app.shared.logical_day import Day, calcular_dia_logico

logger = logging.getLogger(__name__)
UN_MICROSEGUNDO = timedelta(microseconds=1)
MOTIVO_FRONTERAS = "fronteras_historicas_no_verificables"


def utc_now() -> datetime:
    return datetime.now(UTC)


class _VentanaNoVerificable(Exception):
    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


class RepositorioPromediosSemanales(Protocol):
    def configuracion(
        self, usuario_id: uuid.UUID,
    ) -> tuple[UserConfiguration | None, PendingTimeZone | None, DailyLimit | None]: ...

    def sesiones(
        self, usuario_id: uuid.UUID, paquetes: list[str] | None, desde: datetime, hasta: datetime,
    ) -> list[EventoUso]: ...

    def coberturas(
        self, usuario_id: uuid.UUID, paquetes: list[str] | None, desde: datetime, hasta: datetime,
    ) -> list[CoverageEvent]: ...


def _limite_en(limite: DailyLimit | None, instante: datetime) -> tuple[DailyLimitValues, bool]:
    """Misma regla de vigencia histórica del límite usada por #25."""
    valores = effective_values(limite, instante)
    if limite is None or (limite.pending and limite.pending.effective_from <= instante):
        return valores, False
    if limite.effective_from is not None:
        return valores, instante < limite.effective_from
    if limite.version == 1 and limite.updated_at and instante < limite.updated_at:
        return effective_values(None, instante), False
    anterior_a_edicion = limite.updated_at is not None and instante < limite.updated_at
    return valores, anterior_a_edicion and (limite.version > 2 or limite.pending is None)


class PromediosSemanales:
    def __init__(
        self,
        repositorio: RepositorioPromediosSemanales,
        now: Callable[[], datetime] | None = None,
    ):
        self._repositorio = repositorio
        self._now = now or utc_now

    def calcular(
        self, usuario_id: uuid.UUID, paquetes: list[str] | None = None,
    ) -> ResultadoPromedios:
        # Una sola lectura UTC del reloj por solicitud (DEC-027-009).
        ahora = self._now().astimezone(UTC)
        configuracion, zona_pendiente, limite = self._repositorio.configuracion(usuario_id)
        puntos = self._puntos_de_cambio(configuracion, zona_pendiente, limite)

        def configuracion_en(instante: datetime) -> tuple[str, object, bool]:
            zona, zona_verificable = self._zona_en(configuracion, zona_pendiente, instante)
            valores, limite_incierto = _limite_en(limite, instante)
            return zona, valores.reset_time, zona_verificable and not limite_incierto

        try:
            dias, desde, hasta = self._ventana(ahora, configuracion_en, puntos)
        except _VentanaNoVerificable as error:
            logger.error(
                "Ventana semanal no verificable",
                extra={"motivo_operativo": error.motivo},
            )
            raise ApiError(500, "INTERNAL_ERROR") from error

        ventana = [DiaVentana(dia.starts_at, dia.ends_at) for dia in dias]
        sesiones = self._repositorio.sesiones(usuario_id, paquetes, desde, hasta)
        coberturas = self._repositorio.coberturas(usuario_id, paquetes, desde, hasta)
        evidencia = paquetes_con_evidencia(sesiones, coberturas, ventana)
        if paquetes is not None:
            evidencia &= set(paquetes)
        promedios = calcular_promedios(
            evidencia, ventana, sesiones, coberturas,
        )
        return ResultadoPromedios(desde=desde, hasta=hasta, apps=tuple(promedios))

    @staticmethod
    def _puntos_de_cambio(
        configuracion: UserConfiguration | None,
        zona_pendiente: PendingTimeZone | None,
        limite: DailyLimit | None,
    ) -> list[datetime]:
        puntos: set[datetime] = set()
        if configuracion is not None:
            if configuracion.zone_effective_from is not None:
                puntos.add(configuracion.zone_effective_from)
            if configuracion.updated_at is not None:
                puntos.add(configuracion.updated_at)
        if zona_pendiente is not None:
            puntos.add(zona_pendiente.effective_from)
        if limite is not None:
            if limite.effective_from is not None:
                puntos.add(limite.effective_from)
            if limite.updated_at is not None:
                puntos.add(limite.updated_at)
            if limite.pending is not None:
                puntos.add(limite.pending.effective_from)
        return sorted(puntos)

    @staticmethod
    def _zona_en(
        configuracion: UserConfiguration | None,
        zona_pendiente: PendingTimeZone | None,
        instante: datetime,
    ) -> tuple[str, bool]:
        if zona_pendiente is not None and zona_pendiente.effective_from <= instante:
            return zona_pendiente.time_zone, True
        if configuracion is None:
            return DEFAULT_TIME_ZONE, True
        if configuracion.zone_effective_from is not None:
            return configuracion.time_zone, instante >= configuracion.zone_effective_from
        if configuracion.version > 2 and configuracion.updated_at is not None:
            return configuracion.time_zone, instante >= configuracion.updated_at
        return configuracion.time_zone, True

    @staticmethod
    def _calcular_dia(
        instante: datetime, zona: str, reinicio,
    ) -> Day:
        try:
            return calcular_dia_logico(instante, zona, reinicio)
        except (OverflowError, ValueError, KeyError) as error:
            raise _VentanaNoVerificable("configuracion_temporal_invalida") from error

    def _configuracion_constante(
        self,
        inicio: datetime,
        fin: datetime,
        configuracion_en: Callable[[datetime], tuple[str, object, bool]],
        puntos: list[datetime],
    ) -> tuple[str, object] | None:
        zona_inicio, reinicio_inicio, ok_inicio = configuracion_en(inicio)
        zona_fin, reinicio_fin, ok_fin = configuracion_en(fin - UN_MICROSEGUNDO)
        if not (ok_inicio and ok_fin):
            return None
        esperado = (zona_inicio, reinicio_inicio)
        if (zona_fin, reinicio_fin) != esperado:
            return None
        for punto in puntos:
            if inicio < punto < fin:
                zona_antes, reinicio_antes, ok_antes = configuracion_en(punto - UN_MICROSEGUNDO)
                zona_despues, reinicio_despues, ok_despues = configuracion_en(punto)
                if not (ok_antes and ok_despues):
                    return None
                if (zona_antes, reinicio_antes) != esperado or (zona_despues, reinicio_despues) != esperado:
                    return None
        return esperado

    @staticmethod
    def _interrupciones(
        inicio: datetime,
        fin: datetime,
        configuracion_en: Callable[[datetime], tuple[str, object, bool]],
        puntos: list[datetime],
    ) -> list[datetime]:
        interrupciones = []
        for punto in puntos:
            if not (inicio < punto < fin):
                continue
            zona_antes, reinicio_antes, ok_antes = configuracion_en(punto - UN_MICROSEGUNDO)
            zona_despues, reinicio_despues, ok_despues = configuracion_en(punto)
            if not (ok_antes and ok_despues) or (zona_antes, reinicio_antes) != (
                zona_despues, reinicio_despues,
            ):
                interrupciones.append(punto)
        return interrupciones

    def _dia_completo_hasta(
        self,
        limite: datetime,
        configuracion_en: Callable[[datetime], tuple[str, object, bool]],
        puntos: list[datetime],
    ) -> Day:
        while True:
            zona, reinicio, ok = configuracion_en(limite - UN_MICROSEGUNDO)
            if not ok:
                raise _VentanaNoVerificable(MOTIVO_FRONTERAS)
            esperado = (zona, reinicio)
            dia = self._calcular_dia(limite - UN_MICROSEGUNDO, zona, reinicio)
            while dia.ends_at > limite:
                dia = self._calcular_dia(dia.starts_at - UN_MICROSEGUNDO, zona, reinicio)
            if self._configuracion_constante(
                dia.starts_at, dia.ends_at, configuracion_en, puntos,
            ) == esperado:
                return dia
            interrupciones = [
                punto for punto in self._interrupciones(
                    dia.starts_at, dia.ends_at, configuracion_en, puntos,
                ) if punto <= limite
            ]
            if not interrupciones:
                raise _VentanaNoVerificable(MOTIVO_FRONTERAS)
            limite = max(interrupciones)

    def _ultimo_dia_completo(
        self,
        cursor: datetime,
        configuracion_en: Callable[[datetime], tuple[str, object, bool]],
        puntos: list[datetime],
    ) -> Day:
        zona, reinicio, ok = configuracion_en(cursor - UN_MICROSEGUNDO)
        if not ok:
            raise _VentanaNoVerificable(MOTIVO_FRONTERAS)
        esperado = (zona, reinicio)
        candidato = self._calcular_dia(cursor - UN_MICROSEGUNDO, zona, reinicio)
        if candidato.ends_at == cursor and self._configuracion_constante(
            candidato.starts_at, candidato.ends_at, configuracion_en, puntos,
        ) == esperado:
            return candidato
        interrupciones = [
            punto for punto in self._interrupciones(
                candidato.starts_at, candidato.ends_at, configuracion_en, puntos,
            ) if punto <= cursor
        ]
        if not interrupciones:
            raise _VentanaNoVerificable(MOTIVO_FRONTERAS)
        return self._dia_completo_hasta(max(interrupciones), configuracion_en, puntos)

    def _ventana(
        self,
        ahora: datetime,
        configuracion_en: Callable[[datetime], tuple[str, object, bool]],
        puntos: list[datetime],
    ) -> tuple[list[Day], datetime, datetime]:
        zona_actual, reinicio_actual, verificable = configuracion_en(ahora)
        if not verificable:
            raise _VentanaNoVerificable(MOTIVO_FRONTERAS)
        hoy = self._calcular_dia(ahora, zona_actual, reinicio_actual)
        hasta = hoy.starts_at
        zona_inicio, reinicio_inicio, ok_inicio = configuracion_en(hasta)
        if not ok_inicio or (zona_inicio, reinicio_inicio) != (zona_actual, reinicio_actual):
            raise _VentanaNoVerificable(MOTIVO_FRONTERAS)

        cursor = hasta
        dias: list[Day] = []
        for _ in range(DIAS_VENTANA):
            dia = self._ultimo_dia_completo(cursor, configuracion_en, puntos)
            dias.append(dia)
            cursor = dia.starts_at

        dias.reverse()
        return dias, dias[0].starts_at, hasta
