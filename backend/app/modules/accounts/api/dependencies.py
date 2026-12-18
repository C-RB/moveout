from functools import lru_cache

from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.accounts.application.authentication_service import AuthenticationService
from app.modules.accounts.application.password_reset_service import PasswordResetService
from app.modules.accounts.application.profile_service import ProfileService
from app.modules.accounts.application.session_service import SessionService
from app.modules.accounts.infrastructure.crypto import Argon2PasswordHasher, OpaqueTokenGenerator
from app.modules.accounts.infrastructure.email import SmtpPasswordResetEmailSender
from app.modules.accounts.infrastructure.repositories import (
    SqlAccountRepository,
    SqlConfigurationRepository,
    SqlPasswordResetRepository,
    SqlSessionRepository,
    SqlTermsRepository,
)
from app.modules.accounts.infrastructure.tokens import JwtAccessTokenIssuer
from app.modules.gamification.application.challenge_service import PerfilDesafio
from app.modules.gamification.infrastructure.challenge_repository import SqlChallengeRepository
from app.shared.config import settings
from app.shared.database import get_session
from app.shared.rate_limit import ProcessRateLimiter

_limitador_autenticacion = ProcessRateLimiter(settings.jwt_secret)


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


def get_profile_service(session: Session = Depends(get_session)) -> ProfileService:
    desafio = PerfilDesafio(SqlChallengeRepository(session))
    return ProfileService(
        accounts=SqlAccountRepository(session),
        configurations=SqlConfigurationRepository(session),
        commit=session.commit,
        rollback=session.rollback,
        challenge_completed=desafio.challenge_completed,
    )


def get_password_hasher() -> Argon2PasswordHasher:
    return Argon2PasswordHasher(settings)


def get_opaque_token_generator() -> OpaqueTokenGenerator:
    return OpaqueTokenGenerator()


def get_access_token_issuer() -> JwtAccessTokenIssuer:
    return JwtAccessTokenIssuer(settings)


@lru_cache(maxsize=1)
def get_dummy_password_hash() -> str:
    return get_password_hasher().hash("clave-cebo-sin-uso-para-verificar-identidad")


def get_authentication_service(
    session: Session = Depends(get_session),
) -> AuthenticationService:
    return AuthenticationService(
        accounts=SqlAccountRepository(session),
        sessions=SqlSessionRepository(session),
        terms=SqlTermsRepository(session),
        configurations=SqlConfigurationRepository(session),
        password_hasher=get_password_hasher(),
        dummy_password_hash=get_dummy_password_hash(),
        token_generator=get_opaque_token_generator(),
        access_token_issuer=get_access_token_issuer(),
        current_terms_version=settings.current_terms_version,
        default_time_zone=settings.default_time_zone,
        refresh_token_ttl_days=settings.refresh_token_ttl_days,
        commit=session.commit,
        rollback=session.rollback,
    )


def get_session_service(session: Session = Depends(get_session)) -> SessionService:
    return SessionService(
        sessions=SqlSessionRepository(session),
        token_generator=get_opaque_token_generator(),
        access_token_issuer=get_access_token_issuer(),
        refresh_token_ttl_days=settings.refresh_token_ttl_days,
        commit=session.commit,
        rollback=session.rollback,
    )


def get_password_reset_email_sender() -> SmtpPasswordResetEmailSender:
    return SmtpPasswordResetEmailSender(settings)


def get_password_reset_service(
    session: Session = Depends(get_session),
    email_sender: SmtpPasswordResetEmailSender = Depends(get_password_reset_email_sender),
) -> PasswordResetService:
    return PasswordResetService(
        accounts=SqlAccountRepository(session),
        reset_tokens=SqlPasswordResetRepository(session),
        sessions=SqlSessionRepository(session),
        password_hasher=get_password_hasher(),
        token_generator=get_opaque_token_generator(),
        email_sender=email_sender,
        token_ttl_minutes=settings.password_reset_token_ttl_minutes,
        commit=session.commit,
        rollback=session.rollback,
    )


def get_auth_rate_limiter() -> ProcessRateLimiter:
    return _limitador_autenticacion
