import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class OpaqueToken:
    value: str
    digest: str


@dataclass(frozen=True)
class IssuedAccessToken:
    value: str
    expires_in: int


class PasswordHasher(Protocol):
    def hash(self, contrasena: str) -> str: ...

    def verify(self, hash_codificado: str, contrasena: str) -> bool: ...


class OpaqueTokenFactory(Protocol):
    def generate(self) -> OpaqueToken: ...


class AccessTokenIssuer(Protocol):
    def issue(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        now: datetime | None = None,
    ) -> IssuedAccessToken: ...
