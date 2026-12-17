from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.delivery.application.servicio_entregas import ServicioEntregas
from app.modules.delivery.infrastructure.repositorio_entregas import RepositorioSqlEntregas
from app.shared.database import get_session


def obtener_servicio_entregas(sesion: Session = Depends(get_session)) -> ServicioEntregas:
    return ServicioEntregas(RepositorioSqlEntregas(sesion), sesion.commit)
