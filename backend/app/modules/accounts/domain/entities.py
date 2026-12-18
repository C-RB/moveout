import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Account:
    id: uuid.UUID
    email: str
    password_hash: str
    name: str | None
    created_at: datetime
    updated_at: datetime
    version: int


@dataclass(frozen=True)
class UserSession:
    id: uuid.UUID
    user_id: uuid.UUID
    family_id: uuid.UUID
    refresh_token_hash: str
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None


@dataclass(frozen=True)
class PasswordResetToken:
    id: uuid.UUID
    user_id: uuid.UUID
    token_hash: str
    created_at: datetime
    expires_at: datetime
    used_at: datetime | None


@dataclass(frozen=True)
class TermsVersion:
    version: str
    text: str
    published_at: datetime


@dataclass(frozen=True)
class UserConfiguration:
    user_id: uuid.UUID
    intervention_level: str
    time_zone: str
    updated_at: datetime
    version: int
    zone_effective_from: datetime | None = None


@dataclass(frozen=True)
class PendingTimeZone:
    user_id: uuid.UUID
    time_zone: str
    effective_from: datetime
