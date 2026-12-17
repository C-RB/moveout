import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.modules.accounts.domain.entities import UserSession
from app.modules.accounts.domain.repositories import SessionRepository
from app.modules.accounts.domain.security import (
    AccessTokenIssuer,
    OpaqueTokenFactory,
    hash_opaque_token,
)
from app.shared.errors import ApiError


@dataclass(frozen=True)
class RotatedCredentials:
    access_token: str
    refresh_token: str
    expires_in: int
    refresh_expires_at: datetime


class SessionService:
    def __init__(
        self,
        sessions: SessionRepository,
        token_generator: OpaqueTokenFactory,
        access_token_issuer: AccessTokenIssuer,
        refresh_token_ttl_days: int,
        commit: Callable[[], None],
        rollback: Callable[[], None],
    ):
        self._sessions = sessions
        self._token_generator = token_generator
        self._access_token_issuer = access_token_issuer
        self._refresh_token_ttl_days = refresh_token_ttl_days
        self._commit = commit
        self._rollback = rollback

    def renovar(self, refresh_token: str) -> RotatedCredentials:
        resumen = hash_opaque_token(refresh_token)
        try:
            sesion = self._sessions.get_by_refresh_hash(resumen, for_update=True)
            if sesion is None:
                raise ApiError(401, "INVALID_REFRESH_TOKEN")
            ahora = datetime.now(timezone.utc)
            if sesion.revoked_at is not None:
                self._sessions.revoke_family(sesion.family_id, ahora)
                self._commit()
                raise ApiError(401, "INVALID_REFRESH_TOKEN")
            if sesion.expires_at <= ahora:
                raise ApiError(401, "INVALID_REFRESH_TOKEN")

            nuevo_refresh = self._token_generator.generate()
            vence = ahora + timedelta(days=self._refresh_token_ttl_days)
            nueva_sesion = UserSession(
                id=uuid.uuid4(),
                user_id=sesion.user_id,
                family_id=sesion.family_id,
                refresh_token_hash=nuevo_refresh.digest,
                created_at=ahora,
                expires_at=vence,
                revoked_at=None,
            )
            if not self._sessions.rotate_refresh(
                sesion.id, resumen, nueva_sesion, ahora
            ):
                self._sessions.revoke_family(sesion.family_id, ahora)
                self._commit()
                raise ApiError(401, "INVALID_REFRESH_TOKEN")

            acceso = self._access_token_issuer.issue(sesion.user_id, nueva_sesion.id, ahora)
            self._commit()
            return RotatedCredentials(
                access_token=acceso.value,
                refresh_token=nuevo_refresh.value,
                expires_in=acceso.expires_in,
                refresh_expires_at=vence,
            )
        except ApiError:
            raise
        except Exception:
            self._rollback()
            raise

    def cerrar_sesion(self, refresh_token: str) -> None:
        try:
            sesion = self._sessions.get_by_refresh_hash(
                hash_opaque_token(refresh_token), for_update=True
            )
            if sesion is None:
                raise ApiError(401, "INVALID_REFRESH_TOKEN")
            self._sessions.revoke_family(sesion.family_id, datetime.now(timezone.utc))
            self._commit()
        except ApiError:
            raise
        except Exception:
            self._rollback()
            raise
