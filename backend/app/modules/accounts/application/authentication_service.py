import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.modules.accounts.domain.entities import Account, UserSession
from app.modules.accounts.domain.policies import (
    CorreoYaRegistradoError,
    PasswordPolicyError,
    normalizar_correo,
    normalizar_nombre,
    validar_nueva_contrasena,
)
from app.modules.accounts.domain.repositories import (
    AccountRepository,
    ConfigurationRepository,
    SessionRepository,
    TermsRepository,
)
from app.modules.accounts.domain.security import (
    AccessTokenIssuer,
    OpaqueTokenFactory,
    PasswordHasher,
)
from app.shared.errors import ApiError


@dataclass(frozen=True)
class AuthenticatedAccount:
    account: Account
    access_token: str
    refresh_token: str
    expires_in: int
    refresh_expires_at: datetime


class AuthenticationService:
    def __init__(
        self,
        accounts: AccountRepository,
        sessions: SessionRepository,
        terms: TermsRepository,
        configurations: ConfigurationRepository,
        password_hasher: PasswordHasher,
        dummy_password_hash: str,
        token_generator: OpaqueTokenFactory,
        access_token_issuer: AccessTokenIssuer,
        current_terms_version: str,
        default_time_zone: str,
        refresh_token_ttl_days: int,
        commit: Callable[[], None],
        rollback: Callable[[], None],
    ):
        self._accounts = accounts
        self._sessions = sessions
        self._terms = terms
        self._configurations = configurations
        self._password_hasher = password_hasher
        self._dummy_password_hash = dummy_password_hash
        self._token_generator = token_generator
        self._access_token_issuer = access_token_issuer
        self._current_terms_version = current_terms_version
        self._default_time_zone = default_time_zone
        self._refresh_token_ttl_days = refresh_token_ttl_days
        self._commit = commit
        self._rollback = rollback

    def registrar(
        self,
        correo: str,
        contrasena: str,
        nombre: str | None,
        version_terminos: str,
    ) -> AuthenticatedAccount:
        version_actual = self._current_terms_version
        if not version_actual or version_terminos != version_actual:
            raise ApiError(
                422,
                "VALIDATION_ERROR",
                [{"field": "terms_version", "issue": "invalid_terms_version"}],
            )
        if self._terms.get_version(version_actual) is None:
            raise ApiError(500, "TERMS_VERSION_UNAVAILABLE")

        try:
            contrasena_normalizada = validar_nueva_contrasena(contrasena)
            nombre_normalizado = normalizar_nombre(nombre)
        except (PasswordPolicyError, ValueError) as error:
            raise ApiError(
                422,
                "VALIDATION_ERROR",
                [{"field": "password", "issue": "invalid_password"}],
            ) from error

        ahora = datetime.now(timezone.utc)
        cuenta = Account(
            id=uuid.uuid4(),
            email=normalizar_correo(correo),
            password_hash=self._password_hasher.hash(contrasena_normalizada),
            name=nombre_normalizado,
            created_at=ahora,
            updated_at=ahora,
            version=1,
        )

        try:
            cuenta_persistida = self._accounts.add(cuenta)
            self._configurations.create_initial(
                cuenta_persistida.id,
                self._default_time_zone,
            )
            self._terms.record_acceptance(cuenta_persistida.id, version_actual, ahora)
            credenciales = self._crear_sesion(cuenta_persistida, ahora)
            self._commit()
            return credenciales
        except CorreoYaRegistradoError as error:
            self._rollback()
            raise ApiError(409, "EMAIL_ALREADY_REGISTERED") from error
        except Exception:
            self._rollback()
            raise

    def iniciar_sesion(self, correo: str, contrasena: str) -> AuthenticatedAccount:
        correo_normalizado = normalizar_correo(correo)
        cuenta = self._accounts.get_by_email(correo_normalizado, for_update=True)
        hash_verificado = cuenta.password_hash if cuenta is not None else self._dummy_password_hash

        try:
            contrasena_valida = self._password_hasher.verify(hash_verificado, contrasena)
        except ValueError:
            contrasena_valida = False

        if cuenta is None or not contrasena_valida:
            raise ApiError(401, "INVALID_CREDENTIALS")

        try:
            credenciales = self._crear_sesion(cuenta, datetime.now(timezone.utc))
            self._commit()
            return credenciales
        except Exception:
            self._rollback()
            raise

    def _crear_sesion(self, cuenta: Account, ahora: datetime) -> AuthenticatedAccount:
        sesion_id = uuid.uuid4()
        familia_id = uuid.uuid4()
        refresh = self._token_generator.generate()
        vence_refresh = ahora + timedelta(days=self._refresh_token_ttl_days)
        self._sessions.add(
            UserSession(
                id=sesion_id,
                user_id=cuenta.id,
                family_id=familia_id,
                refresh_token_hash=refresh.digest,
                created_at=ahora,
                expires_at=vence_refresh,
                revoked_at=None,
            )
        )
        token_acceso = self._access_token_issuer.issue(cuenta.id, sesion_id, ahora)
        return AuthenticatedAccount(
            account=cuenta,
            access_token=token_acceso.value,
            refresh_token=refresh.value,
            expires_in=token_acceso.expires_in,
            refresh_expires_at=vence_refresh,
        )
