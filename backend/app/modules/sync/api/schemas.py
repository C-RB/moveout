from datetime import datetime

from pydantic import BaseModel

from app.modules.accounts.api.schemas import ProfileSettingsOut
from app.modules.contexts.api.schemas import ActiveContextOut, ContextOut
from app.modules.daily_limit.api.schemas import DailyLimitOut, DayOut, RulesStateOut
from app.modules.exercises.api.schemas import PreferenceOut
from app.modules.rules.api.schemas import RuleOut
from app.modules.sync.application.sync_service import Snapshot


class SyncStateOut(BaseModel):
    settings: ProfileSettingsOut
    daily_limit: DailyLimitOut
    contexts: list[ContextOut]
    active_context: ActiveContextOut
    rules: list[RuleOut]
    rules_state: RulesStateOut
    exercise_preferences: list[PreferenceOut]
    config_version: int
    server_time: datetime
    day: DayOut

    @classmethod
    def from_snapshot(cls, snapshot: Snapshot) -> "SyncStateOut":
        active = snapshot.active_context
        return cls(
            settings=ProfileSettingsOut.from_settings(*snapshot.settings),
            daily_limit=DailyLimitOut.from_limit(snapshot.daily_limit),
            contexts=[ContextOut.from_context(context) for context in snapshot.contexts],
            active_context=ActiveContextOut(
                context_id=active.context_id, source=active.source, occurred_at=active.occurred_at
            ),
            rules=[RuleOut.from_rule(rule) for rule in snapshot.rules],
            rules_state=RulesStateOut.from_state(snapshot.rules_state),
            exercise_preferences=[
                PreferenceOut.from_preference(exercise, preference)
                for exercise, preference in snapshot.exercise_preferences
            ],
            config_version=snapshot.config_version,
            server_time=snapshot.server_time,
            # El día de la instantánea es el mismo del estado de reglas.
            day=DayOut.from_day(snapshot.rules_state.day),
        )


class SyncStateResponse(BaseModel):
    data: SyncStateOut
