from fastapi import Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.accounts.api.dependencies import get_configuration_repository, get_profile_service
from app.modules.contexts.api.dependencies import get_context_service
from app.modules.daily_limit.api.dependencies import get_daily_limit_service, get_rules_state_service
from app.modules.exercises.api.dependencies import get_catalog_service, get_preference_service
from app.modules.rules.api.dependencies import get_rule_service
from app.modules.sync.application.sync_service import SyncService
from app.modules.sync.infrastructure.config_version_repository import SqlConfigVersionRepository
from app.shared.database import get_session


def begin_snapshot(session: Session) -> None:
    """Cierra lo leído hasta ahora y abre una transacción REPEATABLE READ de solo lectura."""
    session.commit()
    session.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    session.execute(text("SET TRANSACTION READ ONLY"))


def get_sync_service(session: Session = Depends(get_session)) -> SyncService:
    # Todos los servicios comparten la misma sesión.
    return SyncService(
        get_daily_limit_service(session),
        get_rules_state_service(session),
        get_rule_service(session),
        get_context_service(session),
        get_preference_service(session, get_catalog_service(session)),
        SqlConfigVersionRepository(session),
        get_profile_service(session),
        get_configuration_repository(session),
        lambda: begin_snapshot(session),
    )
