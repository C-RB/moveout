import uuid
from datetime import datetime
from typing import Protocol

from app.modules.daily_limit.domain.suggestion import CoverageSample, UsageSample


class UsageHistory(Protocol):
    def usage(
        self, user_id: uuid.UUID, app_packages: list[str], starts_at: datetime, ends_at: datetime
    ) -> list[UsageSample]: ...

    def coverage(
        self, user_id: uuid.UUID, app_packages: list[str], starts_at: datetime, ends_at: datetime
    ) -> list[CoverageSample]:
        """Intervalos de monitoreo de esas apps que se cruzan con el rango."""
