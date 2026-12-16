from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field

from app.modules.metrics.domain.entities import (
    AppMetrics,
    DailyMetric,
    Day,
    Extensions,
    Metrics,
    MetricsGroup,
    Period,
    PilotIndicators,
    WeeklySummary,
)


class PeriodOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    start: datetime = Field(alias="from")
    end: datetime = Field(alias="to")
    time_zone: str

    @classmethod
    def from_period(cls, period: Period) -> "PeriodOut":
        return cls(start=period.start, end=period.end, time_zone=period.time_zone)


class SourceBreakdownOut(BaseModel):
    source: str
    count: int
    minutes: int


class ExtensionsOut(BaseModel):
    count: int
    minutes: int
    by_source: list[SourceBreakdownOut]

    @classmethod
    def from_extensions(cls, extensions: Extensions) -> "ExtensionsOut":
        return cls(
            count=extensions.count,
            minutes=extensions.minutes,
            by_source=[
                SourceBreakdownOut(source=item.source, count=item.count, minutes=item.minutes)
                for item in extensions.by_source
            ],
        )


class MetricsOut(BaseModel):
    period: PeriodOut
    screen_seconds: int
    openings: int
    movement_minutes: float
    pauses_proposed: int
    pauses_completed: int
    extensions: ExtensionsOut
    coverage: str
    calculated_at: datetime

    @classmethod
    def from_metrics(cls, metrics: Metrics) -> "MetricsOut":
        return cls(
            period=PeriodOut.from_period(metrics.period),
            screen_seconds=metrics.screen_seconds,
            openings=metrics.openings,
            movement_minutes=metrics.movement_minutes,
            pauses_proposed=metrics.pauses_proposed,
            pauses_completed=metrics.pauses_completed,
            extensions=ExtensionsOut.from_extensions(metrics.extensions),
            coverage=metrics.coverage,
            calculated_at=metrics.calculated_at,
        )


class MetricsGroupOut(BaseModel):
    logical_day: date | None
    app_package: str | None
    metrics: MetricsOut

    @classmethod
    def from_group(cls, group: MetricsGroup) -> "MetricsGroupOut":
        return cls(
            logical_day=group.logical_day,
            app_package=group.app_package,
            metrics=MetricsOut.from_metrics(group.metrics),
        )


class MetricsSummaryOut(BaseModel):
    summary: MetricsOut
    groups: list[MetricsGroupOut]


class MetricsResponse(BaseModel):
    data: MetricsSummaryOut


class DayOut(BaseModel):
    logical_day: date
    starts_at: datetime
    ends_at: datetime
    time_zone: str
    reset_time: time

    @classmethod
    def from_day(cls, day: Day) -> "DayOut":
        return cls(
            logical_day=day.logical_day,
            starts_at=day.starts_at,
            ends_at=day.ends_at,
            time_zone=day.time_zone,
            reset_time=day.reset_time,
        )


class DailyMetricOut(BaseModel):
    day: DayOut
    screen_seconds: int
    movement_minutes: float
    coverage: str

    @classmethod
    def from_daily(cls, daily: DailyMetric) -> "DailyMetricOut":
        return cls(
            day=DayOut.from_day(daily.day),
            screen_seconds=daily.screen_seconds,
            movement_minutes=daily.movement_minutes,
            coverage=daily.coverage,
        )


class WeeklySummaryOut(BaseModel):
    period: PeriodOut
    average_daily_seconds: float
    days: list[DailyMetricOut]
    previous_week_average_daily_seconds: float | None
    change_percent: float | None
    reason: str | None

    @classmethod
    def from_summary(cls, summary: WeeklySummary) -> "WeeklySummaryOut":
        return cls(
            period=PeriodOut.from_period(summary.period),
            average_daily_seconds=summary.average_daily_seconds,
            days=[DailyMetricOut.from_daily(day) for day in summary.days],
            previous_week_average_daily_seconds=summary.previous_week_average_daily_seconds,
            change_percent=summary.change_percent,
            reason=summary.reason,
        )


class WeeklySummaryResponse(BaseModel):
    data: WeeklySummaryOut


class AppDayMetricOut(BaseModel):
    logical_day: date
    usage_seconds: int
    openings: int
    coverage: str


class AppMetricsOut(BaseModel):
    app_package: str
    days: list[AppDayMetricOut]
    mean_session_seconds: float | None

    @classmethod
    def from_app(cls, app: AppMetrics) -> "AppMetricsOut":
        return cls(
            app_package=app.app_package,
            days=[
                AppDayMetricOut(
                    logical_day=day.logical_day,
                    usage_seconds=day.usage_seconds,
                    openings=day.openings,
                    coverage=day.coverage,
                )
                for day in app.days
            ],
            mean_session_seconds=app.mean_session_seconds,
        )


class PilotIndicatorsOut(BaseModel):
    period: PeriodOut
    by_app: list[AppMetricsOut]
    adherence_rate: float | None
    ignored: int
    cancelled: int
    postponements: int
    temporary_limits: int
    roulette_spins: int
    extensions: ExtensionsOut
    retention_2_weeks: bool | None
    retention_4_weeks: bool | None
    coverage: str

    @classmethod
    def from_indicators(cls, indicators: PilotIndicators) -> "PilotIndicatorsOut":
        return cls(
            period=PeriodOut.from_period(indicators.period),
            by_app=[AppMetricsOut.from_app(app) for app in indicators.by_app],
            adherence_rate=indicators.adherence_rate,
            ignored=indicators.ignored,
            cancelled=indicators.cancelled,
            postponements=indicators.postponements,
            temporary_limits=indicators.temporary_limits,
            roulette_spins=indicators.roulette_spins,
            extensions=ExtensionsOut.from_extensions(indicators.extensions),
            retention_2_weeks=indicators.retention_2_weeks,
            retention_4_weeks=indicators.retention_4_weeks,
            coverage=indicators.coverage,
        )


class PilotIndicatorsResponse(BaseModel):
    data: PilotIndicatorsOut
