import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.modules.accounts.domain.entities import PasswordResetToken
from app.modules.accounts.domain.policies import (
    PasswordPolicyError,
    normalizar_correo,
    validar_nueva_contrasena,
)
from app.modules.accounts.domain.repositories import (
    AccountRepository,
    PasswordResetRepository,
    SessionRepository,
)
from app.modules.accounts.domain.security import (
    OpaqueTokenFactory,
    PasswordHasher,
    PasswordResetEmailSender,
    hash_opaque_token,
)
from app.shared.errors import ApiError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PasswordResetEmail:
    correo: str
    token: str


class PasswordResetService:
    def __init__(
        self,
        accounts: AccountRepository,
        reset_tokens: PasswordResetRepository,
        sessions: SessionRepository,
        password_hasher: PasswordHasher,
        token_generator: OpaqueTokenFactory,
        email_sender: PasswordResetEmailSender,
        token_ttl_minutes: int,
        commit: Callable[[], None],
        rollback: Callable[[], None],
    ):
        self._accounts = accounts
        self._reset_tokens = reset_tokens
        self._sessions = sessions
        self._password_hasher = password_hasher
        self._token_generator = token_generator
        self._email_sender = email_sender
        self._token_ttl_minutes = token_ttl_minutes
        self._commit = commit
        self._rollback = rollback

    def solicitar(self, correo: str) -> PasswordResetEmail | None:
        if not self._email_sender.disponible:
            raise ApiError(503, "EMAIL_DELIVERY_UNAVAILABLE")

        ahora = datetime.now(timezone.utc)
        try:
            cuenta = self._accounts.get_by_email(normalizar_correo(correo), for_update=True)
            if cuenta is None:
                return None

            self._reset_tokens.invalidate_for_user(cuenta.id, ahora)
            token = self._token_generator.generate()
            self._reset_tokens.add(
                PasswordResetToken(
                    id=uuid.uuid4(),
                    user_id=cuenta.id,
                    token_hash=token.digest,
                    created_at=ahora,
                    expires_at=ahora + timedelta(minutes=self._token_ttl_minutes),
                    used_at=None,
                )
            )
            self._commit()
            return PasswordResetEmail(correo=cuenta.email, token=token.value)
        except Exception:
            self._rollback()
            raise

    def enviar_correo(self, solicitud: PasswordResetEmail) -> None:
        try:
            self._email_sender.enviar_restablecimiento(solicitud.correo, solicitud.token)
        except Exception:
            logger.warning("No se pudo entregar un correo de restablecimiento")

    def restablecer(self, token: str, contrasena: str) -> None:
        try:
            contrasena_normalizada = validar_nueva_contrasena(contrasena)
        except PasswordPolicyError as error:
            raise ApiError(
                422,
                "VALIDATION_ERROR",
                [{"field": "password", "issue": "invalid_password"}],
            ) from error

        resumen = hash_opaque_token(token)
        ahora_inicial = datetime.now(timezone.utc)

        try:
            candidato = self._reset_tokens.get_by_hash(resumen)
            if (
                candidato is None
                or candidato.used_at is not None
                or candidato.expires_at <= ahora_inicial
            ):
                raise ApiError(422, "INVALID_RESET_TOKEN")

            # El trabajo costoso se reserva para tokens que existen y aún son válidos.
            hash_contrasena = self._password_hasher.hash(contrasena_normalizada)
            cuenta = self._accounts.get(candidato.user_id, for_update=True)
            if cuenta is None:
                raise ApiError(422, "INVALID_RESET_TOKEN")

            token_vigente = self._reset_tokens.get_by_hash(resumen, for_update=True)
            ahora = datetime.now(timezone.utc)
            if (
                token_vigente is None
                or token_vigente.user_id != cuenta.id
                or token_vigente.used_at is not None
                or token_vigente.expires_at <= ahora
            ):
                raise ApiError(422, "INVALID_RESET_TOKEN")
            if not self._reset_tokens.mark_used(token_vigente.id, ahora):
                raise ApiError(422, "INVALID_RESET_TOKEN")
            if not self._accounts.update_password(cuenta.id, hash_contrasena):
                raise ApiError(422, "INVALID_RESET_TOKEN")

            self._reset_tokens.invalidate_for_user(cuenta.id, ahora)
            self._sessions.revoke_user_sessions(cuenta.id, ahora)
            self._commit()
        except ApiError:
            self._rollback()
            raise
        except Exception:
            self._rollback()
            raise
