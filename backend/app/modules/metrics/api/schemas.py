from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.metrics.domain.entities import Extensions, Metrics, MetricsGroup, Period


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
