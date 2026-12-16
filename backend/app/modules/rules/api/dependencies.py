from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.rules.application.rule_service import RuleService
from app.modules.rules.infrastructure.rule_repository import SqlRuleRepository
from app.shared.database import get_session


def get_rule_service(session: Session = Depends(get_session)) -> RuleService:
    return RuleService(SqlRuleRepository(session), session.commit)
