import hashlib
import secrets
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from argon2.low_level import Type

from app.modules.accounts.domain.policies import (
    normalizar_contrasena,
    validar_nueva_contrasena,
)
from app.shared.config import Settings, settings


class PasswordHashError(ValueError):
    """El hash persistido no tiene un formato Argon2 reconocido."""


class Argon2PasswordHasher:
    def __init__(self, config: Settings = settings):
        self._hasher = PasswordHasher(
            time_cost=config.argon2_time_cost,
            memory_cost=config.argon2_memory_cost_kib,
            parallelism=config.argon2_parallelism,
            hash_len=32,
            salt_len=16,
            type=Type.ID,
        )

    def hash(self, password: str) -> str:
        return self._hasher.hash(validar_nueva_contrasena(password))

    def verify(self, encoded_hash: str, password: str) -> bool:
        normalizada = normalizar_contrasena(password)
        if len(normalizada) > 128:
            return False
        try:
            return self._hasher.verify(encoded_hash, normalizada)
        except VerifyMismatchError:
            return False
        except InvalidHashError as error:
            raise PasswordHashError("Hash de contraseña persistido inválido") from error

    def needs_rehash(self, encoded_hash: str) -> bool:
        try:
            return self._hasher.check_needs_rehash(encoded_hash)
        except InvalidHashError as error:
            raise PasswordHashError("Hash de contraseña persistido inválido") from error


@dataclass(frozen=True)
class OpaqueToken:
    value: str
    digest: str


class OpaqueTokenGenerator:
    """Tokens de 256 bits para refresh y restablecimiento de contraseña."""

    def generate(self) -> OpaqueToken:
        value = secrets.token_urlsafe(32)
        return OpaqueToken(value=value, digest=hash_opaque_token(value))


def hash_opaque_token(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
