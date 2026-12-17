from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.daily_limit.infrastructure.daily_limit_repository import SqlDailyLimitRepository
from app.modules.interventions.application.consultar import ConsultarIntervenciones
from app.modules.interventions.application.registrar import RegistrarEvento
from app.modules.interventions.infrastructure.eventos import EventosIntervenciones
from app.modules.interventions.infrastructure.repository import ConsultasIntervenciones
from app.shared.database import get_session


def obtener_consultas(sesion: Session = Depends(get_session)) -> ConsultarIntervenciones:
    return ConsultarIntervenciones(ConsultasIntervenciones(sesion))


def obtener_registro(
    sesion: Session = Depends(get_session),
    consultas: ConsultarIntervenciones = Depends(obtener_consultas),
) -> RegistrarEvento:
    return RegistrarEvento(consultas, EventosIntervenciones(sesion), SqlDailyLimitRepository(sesion), sesion.commit)
