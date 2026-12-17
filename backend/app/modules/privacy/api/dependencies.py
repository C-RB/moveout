from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.privacy.application.consent_service import ConsentService
from app.modules.privacy.application.notice_service import NoticeService
from app.modules.privacy.application.privacy_service import PrivacyService
from app.modules.privacy.infrastructure.consent_repository import SqlConsentRepository
from app.modules.privacy.infrastructure.notice_repository import SqlNoticeRepository
from app.modules.privacy.infrastructure.privacy_request_repository import SqlPrivacyRequestRepository
from app.shared.database import get_session


def get_privacy_service(session: Session = Depends(get_session)) -> PrivacyService:
    return PrivacyService(SqlPrivacyRequestRepository(session), session.commit)


def get_consent_service(session: Session = Depends(get_session)) -> ConsentService:
    return ConsentService(SqlConsentRepository(session), session.commit)


def get_notice_service(session: Session = Depends(get_session)) -> NoticeService:
    return NoticeService(SqlNoticeRepository(session))
