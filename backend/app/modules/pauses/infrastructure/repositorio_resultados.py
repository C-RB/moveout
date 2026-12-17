import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.pauses.domain.resultados import DESENLACES_FINALES, ResultadoGuardado, ResultadoPausa
from app.modules.pauses.infrastructure.models import PauseRow, ResultadoPausaRow


def _columnas(resultado: ResultadoPausa) -> dict:
    return {
        "resultado_pausa_id": resultado.event_id,
        "pausa_id": resultado.pausa_id,
        "metodo": resultado.metodo,
        "desenlace_pausa": resultado.desenlace,
        "repeticiones_contadas": resultado.repeticiones_contadas,
        "series_completadas": resultado.series_completadas,
        "segundos_activos": resultado.segundos_activos,
        "actividad_cumplida": resultado.actividad_cumplida,
        "fecha_ocurrencia": resultado.occurred_at,
    }


def _a_entidad(fila: ResultadoPausaRow) -> ResultadoPausa:
    return ResultadoPausa(
        event_id=fila.resultado_pausa_id,
        pausa_id=fila.pausa_id,
        occurred_at=fila.fecha_ocurrencia,
        metodo=fila.metodo,
        desenlace=fila.desenlace_pausa,
        repeticiones_contadas=fila.repeticiones_contadas,
        series_completadas=fila.series_completadas,
        segundos_activos=fila.segundos_activos,
        actividad_cumplida=fila.actividad_cumplida,
    )


class RepositorioSqlResultados:
    def __init__(self, sesion: Session):
        self._sesion = sesion

    def obtener(self, event_id: uuid.UUID) -> ResultadoGuardado | None:
        fila = self._sesion.get(ResultadoPausaRow, event_id)
        return None if fila is None else ResultadoGuardado(_a_entidad(fila), fila.fecha_recepcion)

    def agregar(self, resultado: ResultadoPausa) -> datetime | None:
        consulta = (
            insert(ResultadoPausaRow)
            .values(**_columnas(resultado))
            .on_conflict_do_nothing()
            .returning(ResultadoPausaRow.fecha_recepcion)
        )
        return self._sesion.execute(consulta).scalar_one_or_none()

    def desenlaces_recientes(self, usuario_id: uuid.UUID, ejercicio_id: uuid.UUID, limite: int) -> list[str]:
        consulta = (
            select(ResultadoPausaRow.desenlace_pausa)
            .join(PauseRow, PauseRow.pausa_id == ResultadoPausaRow.pausa_id)
            .where(
                PauseRow.usuario_id == usuario_id,
                PauseRow.ejercicio_id == ejercicio_id,
                ResultadoPausaRow.desenlace_pausa.in_(DESENLACES_FINALES),
            )
            .order_by(ResultadoPausaRow.fecha_ocurrencia.desc(), ResultadoPausaRow.fecha_recepcion.desc())
            .limit(limite)
        )
        return list(self._sesion.scalars(consulta))
