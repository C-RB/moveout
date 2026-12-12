from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.contexts.application.context_service import ContextService
from app.modules.contexts.infrastructure.active_context_repository import SqlActiveContextRepository
from app.modules.contexts.infrastructure.context_repository import SqlContextRepository
from app.shared.database import get_session


def get_context_service(session: Session = Depends(get_session)) -> ContextService:
    return ContextService(
        SqlContextRepository(session),
        SqlActiveContextRepository(session),
        session.commit,
    )
