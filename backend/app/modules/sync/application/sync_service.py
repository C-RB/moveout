import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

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
        now: Callable[[], datetime] = utc_now,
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
        self._now = now

    def snapshot(self, user_id: uuid.UUID) -> Snapshot:
        # Primero se guardan los cambios que ya debían regir: dentro de la instantánea no se escribe.
        self._daily_limits.get(user_id)
        self._profile.get_settings(user_id)

        # config_version debe identificar exactamente lo que se entrega: todo sale de una misma foto
        # de la base, aunque otra petición guarde un cambio mientras se arma la respuesta.
        self._begin_snapshot()
        now = self._now()
        settings = self._configurations.get_snapshot(user_id)
        if settings[0] is None:
            raise ApiError(404, "RESOURCE_NOT_FOUND")
        return Snapshot(
            settings=(settings[0], settings[1]),
            daily_limit=self._daily_limits.read(user_id),
            contexts=self._all_contexts(user_id),
            active_context=self._contexts.active_context(user_id),
            rules=self._all_rules(user_id),
            rules_state=self._rules_state.read(user_id, now),
            exercise_preferences=self._preferences.list_saved(user_id),
            config_version=self._config_versions.current(user_id),
            server_time=now,
        )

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
