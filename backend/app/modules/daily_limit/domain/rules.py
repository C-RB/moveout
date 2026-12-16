from datetime import time

from app.modules.daily_limit.domain.entities import DailyLimit, DailyLimitValues

DEFAULT_VALUES = DailyLimitValues(
    app_packages=[],
    base_minutes=60,
    reset_time=time(0, 0),
    extensions_enabled=True,
    max_daily_extensions=2,
)


def default_daily_limit() -> DailyLimit:
    """La versión 0 indica que la persona aún no guardó su límite: el primer PUT usa If-Match "0"."""
    return DailyLimit(values=DEFAULT_VALUES, version=0, updated_at=None, pending=None)
