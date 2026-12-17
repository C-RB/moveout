import uuid
from dataclasses import dataclass
from datetime import datetime

LONG_SESSION = "LONG_SESSION"
FREQUENT_USE = "FREQUENT_USE"


@dataclass(frozen=True)
class RuleValues:
    """Parámetros de RuleInput; los de un tipo van en None en el otro (Anexo A.3)."""

    type: str
    app_packages: list[str]
    enabled: bool
    max_minutes: int | None = None
    rest_minutes: int | None = None
    max_usage_minutes: int | None = None
    window_minutes: int | None = None


@dataclass(frozen=True)
class Rule:
    id: uuid.UUID
    user_id: uuid.UUID
    values: RuleValues
    version: int
    updated_at: datetime
