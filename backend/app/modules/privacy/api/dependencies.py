from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.privacy.application.privacy_service import PrivacyService
from app.modules.privacy.infrastructure.privacy_request_repository import SqlPrivacyRequestRepository
from app.shared.database import get_session


def get_privacy_service(session: Session = Depends(get_session)) -> PrivacyService:
    return PrivacyService(SqlPrivacyRequestRepository(session), session.commit)
