from dataclasses import replace
from datetime import datetime, timedelta
from typing import Literal

from app.modules.interventions.domain.entities import (
    Intervention, InterventionAction, InterventionEvent, InterventionState,
)

DESTINOS: dict[InterventionAction, InterventionState] = {
    "ACCEPT_PAUSE": "PAUSE_ACCEPTED",
    "POSTPONE": "POSTPONED",
    "IGNORE": "IGNORED",
    "CANCEL": "CANCELLED",
    "LIMIT_APP": "LIMITED",
}


def aplicar_evento(
    actual: Intervention, evento: InterventionEvent, fin_dia: datetime | None,
) -> Intervention | Literal["INVALID_STATE", "POSTPONE_LIMIT_REACHED"]:
    if actual.state not in ("PENDING", "POSTPONED"):
        return "INVALID_STATE"
    if actual.postponements >= 2 and evento.action not in ("ACCEPT_PAUSE", "LIMIT_APP"):
        return "POSTPONE_LIMIT_REACHED" if evento.action == "POSTPONE" else "INVALID_STATE"

    aplazar = evento.action == "POSTPONE"
    return replace(
        actual,
        state=DESTINOS[evento.action],
        applied_level=evento.applied_level or actual.applied_level,
        postponements=actual.postponements + int(aplazar),
        resume_at=evento.occurred_at + timedelta(seconds=300) if aplazar else None,
        limited_until=fin_dia if evento.action == "LIMIT_APP" else None,
    )
