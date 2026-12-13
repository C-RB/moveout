from dataclasses import dataclass
from datetime import date, datetime, time


@dataclass(frozen=True)
class Day:
    logical_day: date
    starts_at: datetime
    ends_at: datetime
    time_zone: str
    reset_time: time


@dataclass(frozen=True)
class Period:
    start: datetime
    end: datetime
    time_zone: str


@dataclass(frozen=True)
class SourceBreakdown:
    source: str
    count: int
    minutes: int


@dataclass(frozen=True)
class Extensions:
    count: int
    minutes: int
    by_source: list[SourceBreakdown]


@dataclass(frozen=True)
class Metrics:
    period: Period
    screen_seconds: int
    openings: int
    movement_minutes: float
    pauses_proposed: int
    pauses_completed: int
    extensions: Extensions
    coverage: str
    calculated_at: datetime


@dataclass(frozen=True)
class MetricsGroup:
    logical_day: date | None
    app_package: str | None
    metrics: Metrics


@dataclass(frozen=True)
class DailyMetric:
    day: Day
    screen_seconds: int
    movement_minutes: float
    coverage: str


@dataclass(frozen=True)
class WeeklySummary:
    period: Period
    average_daily_seconds: float
    days: list[DailyMetric]
    previous_week_average_daily_seconds: float | None
    change_percent: float | None
    reason: str | None


@dataclass(frozen=True)
class AppDayMetric:
    logical_day: date
    usage_seconds: int
    openings: int
    coverage: str


@dataclass(frozen=True)
class AppMetrics:
    app_package: str
    days: list[AppDayMetric]
    mean_session_seconds: float | None


@dataclass(frozen=True)
class PilotIndicators:
    period: Period
    by_app: list[AppMetrics]
    adherence_rate: float | None
    ignored: int
    cancelled: int
    postponements: int
    temporary_limits: int
    roulette_spins: int
    extensions: Extensions
    retention_2_weeks: bool | None
    retention_4_weeks: bool | None
    coverage: str
