from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.accounts.infrastructure.crypto import Argon2PasswordHasher, OpaqueTokenGenerator
from app.modules.accounts.infrastructure.repositories import (
    SqlAccountRepository,
    SqlConfigurationRepository,
    SqlPasswordResetRepository,
    SqlSessionRepository,
    SqlTermsRepository,
)
from app.modules.accounts.infrastructure.tokens import JwtAccessTokenIssuer
from app.shared.config import settings
from app.shared.database import get_session


def get_account_repository(session: Session = Depends(get_session)) -> SqlAccountRepository:
    return SqlAccountRepository(session)


def get_session_repository(session: Session = Depends(get_session)) -> SqlSessionRepository:
    return SqlSessionRepository(session)


def get_password_reset_repository(
    session: Session = Depends(get_session),
) -> SqlPasswordResetRepository:
    return SqlPasswordResetRepository(session)


def get_terms_repository(session: Session = Depends(get_session)) -> SqlTermsRepository:
    return SqlTermsRepository(session)


def get_configuration_repository(
    session: Session = Depends(get_session),
) -> SqlConfigurationRepository:
    return SqlConfigurationRepository(session)


def get_password_hasher() -> Argon2PasswordHasher:
    return Argon2PasswordHasher(settings)


def get_opaque_token_generator() -> OpaqueTokenGenerator:
    return OpaqueTokenGenerator()


def get_access_token_issuer() -> JwtAccessTokenIssuer:
    return JwtAccessTokenIssuer(settings)
