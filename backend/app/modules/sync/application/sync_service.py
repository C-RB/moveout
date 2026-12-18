import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from app.modules.accounts.application.profile_service import ProfileService
from app.modules.accounts.domain.entities import PendingTimeZone, UserConfiguration
from app.modules.accounts.domain.repositories import ConfigurationRepository
from app.modules.contexts.application.context_service import ContextService
from app.modules.contexts.domain.entities import ActiveContext, Context
from app.modules.daily_limit.application.daily_limit_service import DailyLimitService, utc_now
from app.modules.daily_limit.application.rules_state_service import RulesState, RulesStateService
from app.modules.daily_limit.domain.entities import DailyLimit
from app.modules.exercises.application.preference_service import PreferenceService
from app.modules.exercises.domain.entities import Exercise, Preference
from app.modules.rules.application.rule_service import RuleService
from app.modules.rules.domain.entities import Rule
from app.modules.sync.domain.repositories import ConfigVersionRepository
from app.shared.pagination import MAX_LIMIT
from app.shared.errors import ApiError

# Un conflicto recuperable reintenta con una transacción y un instante nuevos.
MAX_SNAPSHOT_ATTEMPTS = 3
SQLSTATES_RECUPERABLES = {"40001", "40P01"}


def _conflicto_recuperable(error: Exception) -> bool:
    origen = getattr(error, "orig", error)
    return (
        getattr(origen, "sqlstate", None) in SQLSTATES_RECUPERABLES
        or getattr(origen, "pgcode", None) in SQLSTATES_RECUPERABLES
    )


@dataclass(frozen=True)
class Snapshot:
    """Instantánea coherente de la configuración de #28."""

    settings: tuple[UserConfiguration, PendingTimeZone | None]
    daily_limit: DailyLimit
    contexts: list[Context]
    active_context: ActiveContext
    rules: list[Rule]
    rules_state: RulesState
    exercise_preferences: list[tuple[Exercise, Preference]]
    config_version: int
    server_time: datetime


class SyncService:
    def __init__(
        self,
        daily_limits: DailyLimitService,
        rules_state: RulesStateService,
        rules: RuleService,
        contexts: ContextService,
        preferences: PreferenceService,
        config_versions: ConfigVersionRepository,
        profile: ProfileService,
        configurations: ConfigurationRepository,
        begin_snapshot: Callable[[], None],
        now: Callable[[], datetime] | None = None,
        commit: Callable[[], None] | None = None,
        rollback: Callable[[], None] | None = None,
    ):
        self._daily_limits = daily_limits
        self._rules_state = rules_state
        self._rules = rules
        self._contexts = contexts
        self._preferences = preferences
        self._config_versions = config_versions
        self._profile = profile
        self._configurations = configurations
        self._begin_snapshot = begin_snapshot
        self._now = now or utc_now
        self._commit = commit or (lambda: None)
        self._rollback = rollback or (lambda: None)

    def snapshot(self, user_id: uuid.UUID) -> Snapshot:
        for intento in range(MAX_SNAPSHOT_ATTEMPTS):
            try:
                self._begin_snapshot()
                return self._snapshot_attempt(user_id)
            except ApiError:
                self._rollback()
                raise
            except Exception as error:
                self._rollback()
                if intento + 1 < MAX_SNAPSHOT_ATTEMPTS and _conflicto_recuperable(error):
                    continue
                raise

    def _snapshot_attempt(self, user_id: uuid.UUID) -> Snapshot:
        now = self._now()
        if now.tzinfo is None:
            raise ValueError("El instante de la instantánea debe tener zona horaria")
        now = now.astimezone(timezone.utc)

        # Primero se comprueba la configuración: sin ella no se materializa ninguna pendiente.
        config, pending = self._configurations.get_snapshot(user_id)
        if config is None:
            raise ApiError(500, "INTERNAL_ERROR")

        daily_limit = self._daily_limits.get(user_id, now=now, commit=False)
        if pending is not None and pending.effective_from <= now:
            config, pending = self._configurations.get_effective(user_id, now)
            if config is None:
                raise ApiError(500, "INTERNAL_ERROR")

        snapshot = Snapshot(
            settings=(config, pending),
            daily_limit=daily_limit,
            contexts=self._all_contexts(user_id),
            active_context=self._contexts.active_context(user_id),
            rules=self._all_rules(user_id),
            rules_state=self._rules_state.read(user_id, now),
            exercise_preferences=self._preferences.list_saved(user_id),
            config_version=self._config_versions.current(user_id),
            server_time=now,
        )
        self._commit()
        return snapshot

    def _all_rules(self, user_id: uuid.UUID) -> list[Rule]:
        # Todas las no eliminadas, también las deshabilitadas: es la configuración completa.
        rules, cursor = [], None
        while True:
            page = self._rules.list_rules(user_id, None, cursor, MAX_LIMIT)
            rules += page.rules
            if page.next_cursor is None:
                return rules
            cursor = page.next_cursor

    def _all_contexts(self, user_id: uuid.UUID) -> list[Context]:
        contexts, cursor = [], None
        while True:
            page = self._contexts.list_contexts(user_id, cursor, MAX_LIMIT)
            contexts += page.contexts
            if page.next_cursor is None:
                return contexts
            cursor = page.next_cursor
