import uuid

from fastapi import APIRouter, Depends, Response

from app.modules.roulette.api.dependencies import get_acceptance_service, get_spin_service
from app.modules.roulette.api.schemas import AcceptanceResponse, AcceptRequest, SpinRequest, SpinResponse
from app.modules.roulette.application.acceptance_service import AcceptanceService
from app.modules.roulette.application.spin_service import SpinService
from app.shared.auth import current_user_id

router = APIRouter()


@router.post("/interventions/{intervention_id}/roulette/spins", response_model=SpinResponse, status_code=201)
def spin_roulette(
    intervention_id: uuid.UUID,
    body: SpinRequest,
    response: Response,
    user_id: uuid.UUID = Depends(current_user_id),
    service: SpinService = Depends(get_spin_service),
):
    spin, ack = service.spin(user_id, intervention_id, body.event_id, body.occurred_at)
    if ack.status == "DUPLICATE":
        response.status_code = 200  # retransmisión: mismo giro, sin consumir otro
    return SpinResponse.build(spin, ack)


@router.post("/roulette/spins/{spin_id}/accept", response_model=AcceptanceResponse)
def accept_spin(
    spin_id: uuid.UUID,
    body: AcceptRequest,
    user_id: uuid.UUID = Depends(current_user_id),
    service: AcceptanceService = Depends(get_acceptance_service),
):
    return AcceptanceResponse.build(service.accept(user_id, spin_id, body.event_id, body.occurred_at))
