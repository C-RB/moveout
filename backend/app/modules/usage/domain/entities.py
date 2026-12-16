import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class CoverageEvent:

    event_id: uuid.UUID
    user_id: uuid.UUID
    app_package: str
    interval_start: datetime
    interval_end: datetime
    monitoring: str
    reason: str | None
    config_version: int
    occurred_at: datetime


@dataclass(frozen=True)
class StoredCoverageEvent:
    event: CoverageEvent
    received_at: datetime


@dataclass(frozen=True)
class UsageEvent:
    event_id: uuid.UUID
    occurred_at: datetime
    app_package: str
    session_started_at: datetime
    session_ended_at: datetime
    usage_seconds: int
    openings: int
    config_version: int
    received_at: datetime
    local_intervention_id: uuid.UUID | None
