import uuid
from datetime import datetime
from typing import Protocol

from app.modules.accounts.domain.entities import (
    Account,
    PasswordResetToken,
    TermsVersion,
    UserConfiguration,
    UserSession,
    PendingTimeZone,
)


class AccountRepository(Protocol):
    def get(self, user_id: uuid.UUID, *, for_update: bool = False) -> Account | None: ...

    def get_by_email(
        self, normalized_email: str, *, for_update: bool = False
    ) -> Account | None: ...

    def add(self, account: Account) -> Account: ...

    def update_password(self, user_id: uuid.UUID, password_hash: str) -> bool: ...

    def update_name(self, user_id: uuid.UUID, name: str | None, expected_version: int) -> Account | None: ...

    def profile_summary(self, user_id: uuid.UUID, time_zone: str, now: datetime) -> dict: ...


class SessionRepository(Protocol):
    def get_by_refresh_hash(self, token_hash: str, *, for_update: bool = False) -> UserSession | None: ...

    def add(self, session: UserSession) -> None: ...

    def rotate_refresh(
        self,
        session_id: uuid.UUID,
        expected_hash: str,
        replacement: UserSession,
        now: datetime,
    ) -> bool: ...

    def revoke_session(self, session_id: uuid.UUID, now: datetime) -> bool: ...

    def revoke_family(self, family_id: uuid.UUID, now: datetime) -> int: ...

    def revoke_user_sessions(self, user_id: uuid.UUID, now: datetime) -> int: ...

    def is_active(self, session_id: uuid.UUID, user_id: uuid.UUID, now: datetime) -> bool: ...


class PasswordResetRepository(Protocol):
    def get_by_hash(self, token_hash: str, *, for_update: bool = False) -> PasswordResetToken | None: ...

    def add(self, token: PasswordResetToken) -> None: ...

    def mark_used(self, token_id: uuid.UUID, now: datetime) -> bool: ...

    def invalidate_for_user(self, user_id: uuid.UUID, now: datetime) -> int: ...


class TermsRepository(Protocol):
    def get_version(self, version: str) -> TermsVersion | None: ...

    def record_acceptance(self, user_id: uuid.UUID, version: str, accepted_at: datetime) -> None: ...


class ConfigurationRepository(Protocol):
    def create_initial(self, user_id: uuid.UUID, time_zone: str) -> UserConfiguration: ...

    def get(self, user_id: uuid.UUID) -> UserConfiguration | None: ...

    def get_snapshot(
        self, user_id: uuid.UUID,
    ) -> tuple[UserConfiguration | None, PendingTimeZone | None]: ...

    def get_effective(
        self, user_id: uuid.UUID, now: datetime
    ) -> tuple[UserConfiguration | None, PendingTimeZone | None]: ...

    def update_settings(
        self, user_id: uuid.UUID, *, intervention_level: str | None,
        time_zone: str | None, now: datetime,
    ) -> tuple[UserConfiguration, PendingTimeZone | None]: ...
