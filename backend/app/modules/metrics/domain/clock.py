from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


def day_bounds(day: date, zone: ZoneInfo, reset_time: time) -> tuple[datetime, datetime]:
    """Límites UTC del día lógico `day`: desde reset_time local hasta reset_time del día siguiente."""
    start = datetime.combine(day, reset_time, tzinfo=zone).astimezone(timezone.utc)
    end = datetime.combine(day + timedelta(days=1), reset_time, tzinfo=zone).astimezone(timezone.utc)
    return start, end


def logical_day_of(instant: datetime, zone: ZoneInfo, reset_time: time) -> date:
    """El día lógico al que pertenece un instante UTC (RNF-15)."""
    local = instant.astimezone(zone)
    day = local.date()
    if local.timetz().replace(tzinfo=None) < reset_time:
        day -= timedelta(days=1)
    return day
