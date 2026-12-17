from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.interventions.application.consultar import ConsultarIntervenciones
from app.modules.interventions.infrastructure.repository import ConsultasIntervenciones
from app.shared.database import get_session


def obtener_consultas(sesion: Session = Depends(get_session)) -> ConsultarIntervenciones:
    return ConsultarIntervenciones(ConsultasIntervenciones(sesion))
