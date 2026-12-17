import uuid
from dataclasses import dataclass
from datetime import datetime

from app.modules.interventions.domain.entities import Intervention, Reward, RewardDecision
from app.modules.roulette.domain.draw import Draw


@dataclass(frozen=True)
class Spin:
    id: uuid.UUID
    intervention_id: uuid.UUID
    draw: Draw
    occurred_at: datetime  # cuándo lo pidió el cliente
    validated_at: datetime  # cuándo lo sorteó el backend
    accepted: bool
    discarded: bool
