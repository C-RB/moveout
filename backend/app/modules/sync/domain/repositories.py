import uuid
from typing import Protocol


class ConfigVersionRepository(Protocol):
    def current(self, user_id: uuid.UUID) -> int:
        """Revisión global de configuración (config_version); 1 si nunca cambió nada."""
