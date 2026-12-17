from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.usage.application.coverage_service import CoverageService
from app.modules.usage.application.historial_uso import HistorialUso
from app.modules.usage.infrastructure.coverage_repository import SqlCoverageRepository
from app.modules.usage.infrastructure.repositorio_historial import RepositorioSqlHistorialUso
from app.shared.database import get_session


def get_coverage_service(session: Session = Depends(get_session)) -> CoverageService:
    return CoverageService(SqlCoverageRepository(session), session.commit)


def obtener_historial_uso(sesion: Session = Depends(get_session)) -> HistorialUso:
    return HistorialUso(RepositorioSqlHistorialUso(sesion))
