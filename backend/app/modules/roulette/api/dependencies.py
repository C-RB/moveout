from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.daily_limit.api.dependencies import get_daily_quota
from app.modules.roulette.application.acceptance_service import AcceptanceService
from app.modules.roulette.application.spin_service import SpinService
from app.modules.roulette.infrastructure.intervention_repository import SqlInterventionRepository
from app.modules.roulette.infrastructure.spin_repository import SqlSpinRepository
from app.shared.database import get_session


def get_spin_service(session: Session = Depends(get_session)) -> SpinService:
    return SpinService(SqlSpinRepository(session), session.commit)


def get_acceptance_service(session: Session = Depends(get_session)) -> AcceptanceService:
    return AcceptanceService(
        SqlSpinRepository(session),
        SqlInterventionRepository(session),
        get_daily_quota(session),
        session.commit,
    )
