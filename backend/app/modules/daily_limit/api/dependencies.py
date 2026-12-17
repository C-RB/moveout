from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.daily_limit.application.daily_limit_service import DailyLimitService
from app.modules.daily_limit.application.daily_quota import DailyQuota
from app.modules.daily_limit.application.rules_state_service import RulesStateService
from app.modules.daily_limit.application.suggestion_service import SuggestionService
from app.modules.daily_limit.infrastructure.daily_limit_repository import SqlDailyLimitRepository
from app.modules.daily_limit.infrastructure.progress_repository import SqlDailyProgress
from app.modules.daily_limit.infrastructure.usage_history import SqlUsageHistory
from app.modules.rules.infrastructure.rule_repository import SqlRuleRepository
from app.shared.database import get_session


def get_daily_limit_service(session: Session = Depends(get_session)) -> DailyLimitService:
    return DailyLimitService(SqlDailyLimitRepository(session), session.commit)


def get_suggestion_service(session: Session = Depends(get_session)) -> SuggestionService:
    return SuggestionService(SqlDailyLimitRepository(session), SqlUsageHistory(session))


def get_daily_quota(session: Session = Depends(get_session)) -> DailyQuota:
    return DailyQuota(SqlDailyLimitRepository(session), SqlUsageHistory(session), SqlDailyProgress(session))


def get_rules_state_service(session: Session = Depends(get_session)) -> RulesStateService:
    return RulesStateService(
        DailyLimitService(SqlDailyLimitRepository(session), session.commit),
        get_daily_quota(session),
        SqlDailyProgress(session),
        SqlRuleRepository(session),
    )
