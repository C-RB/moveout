"""Acuse común de los eventos que el cliente reintenta con el mismo `event_id`."""
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True)
class Acknowledgement:
    event_id: uuid.UUID
    status: Literal["ACCEPTED", "DUPLICATE"]
    received_at: datetime
