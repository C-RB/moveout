from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.accounts.infrastructure.repositories import SqlConfigurationRepository
from app.modules.contexts.infrastructure.active_context_repository import SqlActiveContextRepository
from app.modules.daily_limit.infrastructure.daily_limit_repository import SqlDailyLimitRepository
from app.modules.rules.infrastructure.rule_repository import SqlRuleRepository
from app.modules.sync.infrastructure.config_version_repository import SqlConfigVersionRepository
from app.modules.usage.application.sincronizar_uso import SincronizarUso
from app.modules.usage.infrastructure.repositorio_lote import RepositorioSqlLoteUso
from app.modules.usage.application.coverage_service import CoverageService
from app.modules.usage.application.historial_uso import HistorialUso
from app.modules.usage.application.promedios_semanales import PromediosSemanales
from app.modules.usage.infrastructure.coverage_repository import SqlCoverageRepository
from app.modules.usage.infrastructure.repositorio_historial import RepositorioSqlHistorialUso
from app.modules.usage.infrastructure.repositorio_promedios_semanales import RepositorioSqlPromediosSemanales
from app.shared.database import get_session


def get_coverage_service(session: Session = Depends(get_session)) -> CoverageService:
    return CoverageService(SqlCoverageRepository(session), session.commit)


def obtener_historial_uso(sesion: Session = Depends(get_session)) -> HistorialUso:
    return HistorialUso(RepositorioSqlHistorialUso(sesion))


def obtener_promedios_semanales(sesion: Session = Depends(get_session)) -> PromediosSemanales:
    return PromediosSemanales(RepositorioSqlPromediosSemanales(sesion))



def obtener_sincronizacion_uso(sesion: Session = Depends(get_session)) -> SincronizarUso:
    return SincronizarUso(
        RepositorioSqlLoteUso(sesion), SqlDailyLimitRepository(sesion), SqlRuleRepository(sesion),
        SqlConfigurationRepository(sesion), SqlConfigVersionRepository(sesion),
        SqlActiveContextRepository(sesion), sesion.commit,
    )
