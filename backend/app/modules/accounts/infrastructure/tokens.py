import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import jwt

from app.shared.config import Settings, settings


@dataclass(frozen=True)
class IssuedAccessToken:
    value: str
    expires_in: int


class JwtAccessTokenIssuer:
    def __init__(self, config: Settings = settings):
        self._config = config

    def issue(
        self,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        now: datetime | None = None,
    ) -> IssuedAccessToken:
        issued_at = now or datetime.now(timezone.utc)
        if issued_at.tzinfo is None:
            raise ValueError("La fecha de emisión debe incluir zona horaria")
        expires_at = issued_at + timedelta(seconds=self._config.access_token_ttl_seconds)
        claims = {
            "sub": str(user_id),
            "sid": str(session_id),
            "jti": str(uuid.uuid4()),
            "iat": int(issued_at.timestamp()),
            "exp": int(expires_at.timestamp()),
        }
        return IssuedAccessToken(
            value=jwt.encode(claims, self._config.jwt_secret, algorithm=self._config.jwt_algorithm),
            expires_in=self._config.access_token_ttl_seconds,
        )
