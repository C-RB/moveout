from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime

from app.modules.gamification.application.challenge_evaluator import EvaluadorDesafios
from app.modules.gamification.application.challenge_temporal import (
    ConfiguracionTemporal,
    PeriodoNoVerificable,
)
from app.modules.gamification.domain.challenges import (
    ChallengeEvaluation,
    resolver_progreso,
    seleccionar_codigo_desafio,
)
from app.modules.gamification.domain.entities import (
    Challenge,
    ChallengePeriod,
    DesafioSemanalRegistrado,
)
from app.modules.gamification.domain.repositories import ChallengeRepository
from app.shared.errors import ApiError
from app.shared.pagination import decode_cursor, encode_cursor

logger = logging.getLogger(__name__)


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class ChallengePage:
    challenges: list[Challenge]
    next_cursor: str | None


def _etiqueta_semana(week_start: date) -> str:
    return f"week:{week_start.isoformat()}"


class ChallengeService:
    def __init__(
        self,
        repositorio: ChallengeRepository,
        commit: Callable[[], None],
        rollback: Callable[[], None],
        now: Callable[[], datetime] | None = None,
    ):
        self._repositorio = repositorio
        self._commit = commit
        self._rollback = rollback
        self._now = now or utc_now

    def listar(
        self,
        user_id: uuid.UUID,
        week_start: date | None,
        cursor: str | None,
        limit: int,
    ) -> ChallengePage:
        try:
            ahora = self._now().astimezone(UTC)
            # DEC-045-015: el bloqueo por usuario precede a configuración y asignaciones.
            self._repositorio.bloquear_usuario(user_id)
            configuracion = self._repositorio.configuracion(user_id)
            temporal = ConfiguracionTemporal(*configuracion)
            try:
                semana_actual = temporal.semana_actual(ahora)
            except PeriodoNoVerificable:
                raise ApiError(500, "INTERNAL_ERROR") from None

            if week_start is not None:
                etiqueta = _etiqueta_semana(week_start)
                if cursor is not None:
                    # Continuación: valida una fila existente y no materializa semanas nuevas.
                    self._validar_cursor(user_id, cursor, etiqueta, semana_actual, week_start)
                    registros: list[DesafioSemanalRegistrado] = []
                else:
                    if week_start == semana_actual:
                        self._asegurar_asignacion(user_id, week_start)
                    registro = self._repositorio.buscar_asignacion(user_id, week_start)
                    registros = [registro] if registro is not None else []
            else:
                etiqueta = "history"
                if cursor is not None:
                    posicion = self._validar_cursor(
                        user_id, cursor, etiqueta, semana_actual, None,
                    )
                    antes_de = posicion.week_start
                else:
                    self._asegurar_asignacion(user_id, semana_actual)
                    antes_de = None
                registros = self._repositorio.listar_historial(
                    user_id, semana_actual, antes_de, limit + 1,
                )

            hay_mas = len(registros) > limit
            pagina = registros[:limit]
            siguiente = (
                encode_cursor(etiqueta, pagina[-1].id) if hay_mas and pagina else None
            )
            desafios: list[Challenge] = []
            for registro in pagina:
                try:
                    periodo = temporal.resolver_semana(registro.week_start)
                except PeriodoNoVerificable:
                    raise ApiError(500, "INTERNAL_ERROR") from None
                desafios.append(self._evaluar_registro(registro, periodo, ahora, temporal))
            self._commit()
            return ChallengePage(desafios, siguiente)
        except Exception:
            self._rollback()
            raise

    def resolver_vigente(
        self,
        user_id: uuid.UUID,
        ahora: datetime,
        temporal: ConfiguracionTemporal,
        *,
        degradar_periodo: bool = False,
    ) -> Challenge | None:
        """Resuelve, evalúa y persiste la semana vigente sin confirmar la transacción.

        Con ``degradar_periodo=True`` (#44, DEC-044-007), un periodo no verificable
        devuelve ``None`` sin inventar ni modificar una asignación. #45 conserva su
        manejo de error 500 al no usar la degradación.
        """
        try:
            semana_actual = temporal.semana_actual(ahora)
        except PeriodoNoVerificable:
            if degradar_periodo:
                return None
            raise ApiError(500, "INTERNAL_ERROR") from None
        if degradar_periodo:
            try:
                periodo = temporal.resolver_semana(semana_actual)
            except PeriodoNoVerificable:
                return None
            registro = self._asegurar_asignacion(user_id, semana_actual)
        else:
            registro = self._asegurar_asignacion(user_id, semana_actual)
            try:
                periodo = temporal.resolver_semana(semana_actual)
            except PeriodoNoVerificable:
                raise ApiError(500, "INTERNAL_ERROR") from None
        return self._evaluar_registro(registro, periodo, ahora, temporal)

    def _evaluar_registro(
        self,
        registro: DesafioSemanalRegistrado,
        periodo,
        ahora: datetime,
        temporal: ConfiguracionTemporal,
    ) -> Challenge:
        evaluacion = EvaluadorDesafios(
            self._repositorio, temporal, ahora,
        ).evaluar(registro, periodo)
        persistido = self._persistir(registro, evaluacion)
        return Challenge(
            id=registro.id,
            code=registro.code,
            name=registro.name,
            condition=registro.condition,
            period=ChallengePeriod(
                start=periodo.start.astimezone(UTC),
                end=periodo.end.astimezone(UTC),
                time_zone=periodo.time_zone,
            ),
            current=persistido.current,
            target=registro.target,
            details=evaluacion.details,
            completed=persistido.completed,
            completed_at=(
                persistido.completed_at.astimezone(UTC)
                if persistido.completed_at is not None else None
            ),
        )

    def _asegurar_asignacion(self, user_id: uuid.UUID, week_start: date) -> DesafioSemanalRegistrado:
        existente = self._repositorio.buscar_asignacion(user_id, week_start)
        if existente is not None:
            return existente
        definiciones = self._repositorio.definiciones()
        try:
            code = seleccionar_codigo_desafio(
                user_id,
                week_start,
                definiciones,
                self._repositorio.codigo_semana_anterior(user_id, week_start),
            )
        except ValueError:
            raise ApiError(500, "INTERNAL_ERROR") from None
        return self._repositorio.crear_asignacion(user_id, week_start, code)

    def _validar_cursor(
        self,
        user_id: uuid.UUID,
        cursor: str,
        etiqueta: str,
        semana_actual: date,
        week_start: date | None,
    ) -> DesafioSemanalRegistrado:
        nombre, identificador = decode_cursor(cursor)
        if nombre != etiqueta or encode_cursor(nombre, identificador) != cursor:
            raise ApiError(400, "INVALID_CURSOR")
        asignacion = self._repositorio.buscar_asignacion_por_id(user_id, identificador)
        if asignacion is None:
            raise ApiError(400, "INVALID_CURSOR")
        if week_start is not None:
            if asignacion.week_start != week_start:
                raise ApiError(400, "INVALID_CURSOR")
        elif asignacion.week_start > semana_actual:
            raise ApiError(400, "INVALID_CURSOR")
        return asignacion

    def _persistir(
        self, registro: DesafioSemanalRegistrado, evaluacion: ChallengeEvaluation,
    ) -> DesafioSemanalRegistrado:
        resuelto = resolver_progreso(
            evaluacion,
            current_previo=registro.current,
            completed_previo=registro.completed,
            completed_at_previo=registro.completed_at,
            target=registro.target,
        )
        avance = max(0, min(resuelto.current, registro.target))
        completado = resuelto.completed
        fecha = resuelto.completed_at if completado else None
        if fecha is None and completado:
            # El esquema exige coherencia entre completado y fecha_completado.
            completado = False
        return self._actualizar(registro, avance, completado, fecha)

    def _actualizar(
        self,
        registro: DesafioSemanalRegistrado,
        avance: int,
        completado: bool,
        fecha: datetime | None,
    ) -> DesafioSemanalRegistrado:
        self._repositorio.actualizar_progreso(registro.id, avance, completado, fecha)
        return DesafioSemanalRegistrado(
            id=registro.id,
            user_id=registro.user_id,
            code=registro.code,
            week_start=registro.week_start,
            name=registro.name,
            condition=registro.condition,
            target=registro.target,
            current=avance,
            completed=completado,
            completed_at=fecha,
        )


class PerfilDesafio:
    """Evaluador de solo lectura para `challenge_completed` del perfil (DEC-045-019)."""

    def __init__(self, repositorio: ChallengeRepository):
        self._repositorio = repositorio

    def challenge_completed(self, user_id: uuid.UUID, now: datetime) -> bool:
        try:
            configuracion = self._repositorio.configuracion(user_id)
            temporal = ConfiguracionTemporal(*configuracion)
            try:
                semana_actual = temporal.semana_actual(now)
            except PeriodoNoVerificable:
                return False
            registro = self._repositorio.buscar_asignacion(user_id, semana_actual)
            if registro is None:
                return False
            try:
                periodo = temporal.resolver_semana(semana_actual)
            except PeriodoNoVerificable:
                # El lunes vigente sí es verificable: se conserva lo previamente acreditado.
                return bool(registro.completed)
            evaluacion = EvaluadorDesafios(
                self._repositorio, temporal, now,
            ).evaluar(registro, periodo)
            return resolver_progreso(
                evaluacion,
                current_previo=registro.current,
                completed_previo=registro.completed,
                completed_at_previo=registro.completed_at,
                target=registro.target,
            ).completed
        except PeriodoNoVerificable:
            return False
