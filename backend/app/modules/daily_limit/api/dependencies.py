from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.daily_limit.application.daily_limit_service import DailyLimitService
from app.modules.daily_limit.infrastructure.daily_limit_repository import SqlDailyLimitRepository
from app.shared.database import get_session


def get_daily_limit_service(session: Session = Depends(get_session)) -> DailyLimitService:
    return DailyLimitService(SqlDailyLimitRepository(session), session.commit)
