from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.roulette.application.spin_service import SpinService
from app.modules.roulette.infrastructure.spin_repository import SqlSpinRepository
from app.shared.database import get_session


def get_spin_service(session: Session = Depends(get_session)) -> SpinService:
    return SpinService(SqlSpinRepository(session), session.commit)
