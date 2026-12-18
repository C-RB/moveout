import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.modules.accounts.domain.entities import Account, PendingTimeZone, UserConfiguration
from app.modules.accounts.domain.policies import normalizar_nombre
from app.modules.accounts.domain.repositories import AccountRepository, ConfigurationRepository
from app.shared.errors import ApiError


@dataclass(frozen=True)
class ProfileView:
    account: Account
    intervention_level: str
    gamification: dict


class ProfileService:
    def __init__(
        self,
        accounts: AccountRepository,
        configurations: ConfigurationRepository,
        commit: Callable[[], None],
        rollback: Callable[[], None],
        challenge_completed: Callable[[uuid.UUID, datetime], bool] | None = None,
    ):
        self._accounts = accounts
        self._configurations = configurations
        self._commit = commit
        self._rollback = rollback
        self._challenge_completed = challenge_completed

    def get_profile(self, user_id: uuid.UUID) -> ProfileView:
        try:
            now = datetime.now(timezone.utc)
            config, _ = self._configurations.get_effective(user_id, now)
            account = self._accounts.get(user_id)
            if config is None or account is None:
                raise ApiError(404, "RESOURCE_NOT_FOUND")
            summary = self._accounts.profile_summary(user_id, config.time_zone, now)
            summary["challenge_completed"] = bool(
                self._challenge_completed(user_id, now)
                if self._challenge_completed is not None else False
            )
            self._commit()
            return ProfileView(account, config.intervention_level, summary)
        except Exception:
            self._rollback()
            raise

    def update_profile(self, user_id: uuid.UUID, name: str | None, expected_version: int) -> Account:
        try:
            account = self._accounts.get(user_id, for_update=True)
            if account is None:
                raise ApiError(404, "RESOURCE_NOT_FOUND")
            try:
                normalized_name = normalizar_nombre(name)
            except ValueError as error:
                raise ApiError(422, "VALIDATION_ERROR", [{"field": "name", "issue": "invalid_name"}]) from error
            updated = self._accounts.update_name(user_id, normalized_name, expected_version)
            if updated is None:
                raise ApiError(412, "VERSION_CONFLICT")
            self._commit()
            return updated
        except Exception:
            self._rollback()
            raise

    def get_settings(self, user_id: uuid.UUID) -> tuple[UserConfiguration, PendingTimeZone | None]:
        try:
            config, pending = self._configurations.get_effective(user_id, datetime.now(timezone.utc))
            if config is None:
                raise ApiError(404, "RESOURCE_NOT_FOUND")
            self._commit()
            return config, pending
        except Exception:
            self._rollback()
            raise

    def update_settings(
        self,
        user_id: uuid.UUID,
        *,
        intervention_level: str | None,
        time_zone: str | None,
        expected_version: int,
    ) -> tuple[UserConfiguration, PendingTimeZone | None]:
        try:
            now = datetime.now(timezone.utc)
            current, _ = self._configurations.get_effective(user_id, now)
            if current is None:
                raise ApiError(404, "RESOURCE_NOT_FOUND")
            if current.version != expected_version:
                raise ApiError(412, "VERSION_CONFLICT")
            if intervention_level is None and time_zone is None:
                raise ApiError(422, "VALIDATION_ERROR", [{"field": "body", "issue": "empty_patch"}])
            if time_zone is not None:
                try:
                    ZoneInfo(time_zone)
                except (ZoneInfoNotFoundError, ValueError) as error:
                    raise ApiError(422, "VALIDATION_ERROR", [{"field": "time_zone", "issue": "invalid_iana_zone"}]) from error
            updated, pending = self._configurations.update_settings(
                user_id, intervention_level=intervention_level, time_zone=time_zone, now=now
            )
            self._commit()
            return updated, pending
        except Exception:
            self._rollback()
            raise
