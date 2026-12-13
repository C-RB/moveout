import uuid

from fastapi import APIRouter, Depends

from app.modules.usage.api.dependencies import get_coverage_service
from app.modules.usage.api.schemas import CoverageEventIn
from app.modules.usage.application.coverage_service import CoverageService
from app.shared.auth import current_user_id
from app.shared.schemas import AckOut, AckResponse

router = APIRouter()


@router.post("/usage-coverage/events", response_model=AckResponse)
def register_coverage_event(
    body: CoverageEventIn,
    user_id: uuid.UUID = Depends(current_user_id),
    service: CoverageService = Depends(get_coverage_service),
):
    ack = service.register(body.to_event(user_id))
    return AckResponse(data=AckOut.from_acknowledgement(ack))
