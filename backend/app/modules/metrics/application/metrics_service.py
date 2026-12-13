import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.modules.metrics.domain.clock import day_bounds, logical_day_of
from app.modules.metrics.domain.entities import (
    AppDayMetric,
    AppMetrics,
    DailyMetric,
    Day,
    Extensions,
    Metrics,
    MetricsGroup,
    Period,
    PilotIndicators,
    SourceBreakdown,
    WeeklySummary,
)
from app.modules.metrics.domain.repositories import (
    CoverageRow,
    ExtensionRow,
    InterventionRow,
    MetricsRepository,
    MovementRow,
    UsageRow,
)
from app.shared.errors import ApiError

MAX_RANGE_DAYS = 180


@dataclass(frozen=True)
class Collected:
    usage: list[UsageRow]
    movement: list[MovementRow]
    interventions: list[InterventionRow]
    extensions: list[ExtensionRow]
    coverage: list[CoverageRow]


class MetricsService:
    def __init__(self, repository: MetricsRepository):
        self._repo = repository

    # ------------------------------------------------------------- #41 /metrics

    def list_metrics(
        self, user_id: uuid.UUID, start: datetime, end: datetime, group_by: str | None
    ) -> tuple[Metrics, list[MetricsGroup]]:
        zone_name, reset_time = self._repo.timezone_config(user_id)
        zone = ZoneInfo(zone_name)
        collected = self._collect(user_id, start, end)
        summary = self._aggregate(collected, start, end, zone_name)

        if group_by == "DAY":
            groups = [
                MetricsGroup(
                    logical_day=day,
                    app_package=None,
                    metrics=self._aggregate(self._filter(collected, ds, de), ds, de, zone_name),
                )
                for day, ds, de in self._days_in(start, end, zone, reset_time)
            ]
        elif group_by == "APP":
            groups = [
                MetricsGroup(
                    logical_day=None,
                    app_package=app,
                    metrics=self._app_metrics(collected, app, start, end, zone_name),
                )
                for app in sorted({row.app_package for row in collected.usage})
            ]
        else:
            groups = []
        return summary, groups

    # --------------------------------------------------------- #42 weekly-summary

    def weekly_summary(self, user_id: uuid.UUID, week_start: date) -> WeeklySummary:
        zone_name, reset_time = self._repo.timezone_config(user_id)
        zone = ZoneInfo(zone_name)
        week_start_at, _ = day_bounds(week_start, zone, reset_time)
        _, week_end_at = day_bounds(week_start + timedelta(days=7), zone, reset_time)

        collected = self._collect(user_id, week_start_at, week_end_at)
        days = []
        for offset in range(7):
            day = week_start + timedelta(days=offset)
            ds, de = day_bounds(day, zone, reset_time)
            rows = self._filter(collected, ds, de)
            days.append(
                DailyMetric(
                    day=Day(day, ds, de, zone_name, reset_time),
                    screen_seconds=sum(row.usage_seconds for row in rows.usage),
                    movement_minutes=round(sum(row.active_seconds for row in rows.movement) / 60, 2),
                    coverage=self._coverage(rows.coverage),
                )
            )

        average = round(sum(day.screen_seconds for day in days) / 7, 2)

        previous_start, _ = day_bounds(week_start - timedelta(days=7), zone, reset_time)
        previous = self._collect(user_id, previous_start, week_start_at)
        previous_average, change_percent, reason = self._baseline(average, previous.usage)

        return WeeklySummary(
            period=Period(week_start_at, week_end_at, zone_name),
            average_daily_seconds=average,
            days=days,
            previous_week_average_daily_seconds=previous_average,
            change_percent=change_percent,
            reason=reason,
        )

    # ------------------------------------------------------ #43 pilot-indicators

    def pilot_indicators(self, user_id: uuid.UUID, start: datetime, end: datetime) -> PilotIndicators:
        zone_name, reset_time = self._repo.timezone_config(user_id)
        zone = ZoneInfo(zone_name)
        collected = self._collect(user_id, start, end)

        by_app = []
        for app in sorted({row.app_package for row in collected.usage}):
            usage = [row for row in collected.usage if row.app_package == app]
            by_day: dict[date, list[UsageRow]] = {}
            for row in usage:
                by_day.setdefault(logical_day_of(row.occurred_at, zone, reset_time), []).append(row)
            days = []
            for day, rows in sorted(by_day.items()):
                ds, de = day_bounds(day, zone, reset_time)
                days.append(
                    AppDayMetric(
                        logical_day=day,
                        usage_seconds=sum(row.usage_seconds for row in rows),
                        openings=sum(row.openings for row in rows),
                        coverage=self._coverage_overlapping(collected.coverage, ds, de),
                    )
                )
            mean_session = (
                round(sum(row.session_seconds for row in usage) / len(usage), 2) if usage else None
            )
            by_app.append(AppMetrics(app_package=app, days=days, mean_session_seconds=mean_session))

        proposed = len(collected.interventions)
        completed = len(collected.movement)
        return PilotIndicators(
            period=Period(start, end, zone_name),
            by_app=by_app,
            adherence_rate=round(completed / proposed * 100, 2) if proposed else None,
            ignored=sum(1 for row in collected.interventions if row.state == "IGNORED"),
            cancelled=sum(1 for row in collected.interventions if row.state == "CANCELLED"),
            postponements=sum(row.postponements for row in collected.interventions),
            temporary_limits=sum(1 for row in collected.interventions if row.state == "LIMITED"),
            roulette_spins=self._repo.roulette_spins(user_id, start, end),
            extensions=self._extensions(collected.extensions),
            # La retención exige definir la cohorte de referencia; pendiente del piloto.
            retention_2_weeks=None,
            retention_4_weeks=None,
            coverage=self._coverage(collected.coverage),
        )

    # ------------------------------------------------------------------ helpers

    def _collect(self, user_id: uuid.UUID, start: datetime, end: datetime) -> Collected:
        return Collected(
            usage=self._repo.usage_rows(user_id, start, end),
            movement=self._repo.movement_rows(user_id, start, end),
            interventions=self._repo.intervention_rows(user_id, start, end),
            extensions=self._repo.extension_rows(user_id, start, end),
            coverage=self._repo.coverage_rows(user_id, start, end),
        )

    def _filter(self, collected: Collected, start: datetime, end: datetime) -> Collected:
        return Collected(
            usage=[row for row in collected.usage if start <= row.occurred_at < end],
            movement=[row for row in collected.movement if start <= row.occurred_at < end],
            interventions=[row for row in collected.interventions if start <= row.occurred_at < end],
            extensions=[row for row in collected.extensions if start <= row.occurred_at < end],
            coverage=[
                row for row in collected.coverage if row.interval_start < end and row.interval_end > start
            ],
        )

    def _aggregate(self, collected: Collected, start: datetime, end: datetime, zone: str) -> Metrics:
        return Metrics(
            period=Period(start, end, zone),
            screen_seconds=sum(row.usage_seconds for row in collected.usage),
            openings=sum(row.openings for row in collected.usage),
            movement_minutes=round(sum(row.active_seconds for row in collected.movement) / 60, 2),
            pauses_proposed=len(collected.interventions),
            pauses_completed=len(collected.movement),
            extensions=self._extensions(collected.extensions),
            coverage=self._coverage(collected.coverage),
            calculated_at=datetime.now(timezone.utc),
        )

    def _app_metrics(
        self, collected: Collected, app: str, start: datetime, end: datetime, zone: str
    ) -> Metrics:
        usage = [row for row in collected.usage if row.app_package == app]
        return Metrics(
            period=Period(start, end, zone),
            screen_seconds=sum(row.usage_seconds for row in usage),
            openings=sum(row.openings for row in usage),
            # Las pausas y recompensas no se asocian a una app: solo se agrega uso.
            movement_minutes=0.0,
            pauses_proposed=0,
            pauses_completed=0,
            extensions=Extensions(0, 0, []),
            coverage=self._coverage(collected.coverage),
            calculated_at=datetime.now(timezone.utc),
        )

    def _extensions(self, rows: list[ExtensionRow]) -> Extensions:
        by_source: dict[str, list[ExtensionRow]] = {}
        for row in rows:
            by_source.setdefault(row.source, []).append(row)
        breakdown = [
            SourceBreakdown(
                source=source,
                count=sum(row.minutes > 0 for row in source_rows),
                minutes=sum(row.minutes for row in source_rows),
            )
            for source, source_rows in sorted(by_source.items())
        ]
        return Extensions(
            count=sum(item.count for item in breakdown),
            minutes=sum(item.minutes for item in breakdown),
            by_source=breakdown,
        )

    def _coverage(self, rows: list[CoverageRow]) -> str:
        if not rows:
            return "UNKNOWN"
        if any(row.monitoring == "UNAVAILABLE" for row in rows):
            return "PARTIAL"
        return "COMPLETE"

    def _coverage_overlapping(self, rows: list[CoverageRow], start: datetime, end: datetime) -> str:
        return self._coverage(
            [row for row in rows if row.interval_start < end and row.interval_end > start]
        )

    def _days_in(
        self, start: datetime, end: datetime, zone: ZoneInfo, reset_time: time
    ) -> list[tuple[date, datetime, datetime]]:
        first = logical_day_of(start, zone, reset_time)
        last = logical_day_of(end - timedelta(microseconds=1), zone, reset_time)
        result = []
        day = first
        while day <= last:
            ds, de = day_bounds(day, zone, reset_time)
            result.append((day, max(ds, start), min(de, end)))
            day += timedelta(days=1)
        return result

    def _baseline(self, current_average: float, previous_usage: list[UsageRow]) -> tuple[float | None, float | None, str | None]:
        if not previous_usage:
            return None, None, "NO_BASELINE"
        previous_average = round(sum(row.usage_seconds for row in previous_usage) / 7, 2)
        if previous_average == 0:
            return 0.0, None, "BASELINE_ZERO"
        change = round((current_average - previous_average) / previous_average * 100, 2)
        return previous_average, change, None


def validate_range(start: datetime, end: datetime) -> None:
    if end <= start:
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "to", "issue": "must_be_after_from"}])
    if end - start > timedelta(days=MAX_RANGE_DAYS):
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "to", "issue": "range_too_large"}])


def validate_monday(week_start: date) -> None:
    if week_start.weekday() != 0:
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "week_start", "issue": "not_monday"}])
