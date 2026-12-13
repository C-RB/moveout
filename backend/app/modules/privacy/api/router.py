import uuid

from fastapi import APIRouter, Depends

from app.modules.privacy.api.dependencies import get_privacy_service
from app.modules.privacy.api.schemas import PrivacyRequestIn, PrivacyRequestOut, PrivacyRequestResponse
from app.modules.privacy.application.privacy_service import PrivacyService
from app.shared.auth import current_user_id

router = APIRouter()


@router.post("/me/privacy-requests", response_model=PrivacyRequestResponse, status_code=202)
def create_privacy_request(
    body: PrivacyRequestIn,
    user_id: uuid.UUID = Depends(current_user_id),
    service: PrivacyService = Depends(get_privacy_service),
):
    request = service.create(user_id, body.operation_id, body.to_values())
    return PrivacyRequestResponse(data=PrivacyRequestOut.from_request(request))


@router.get("/me/privacy-requests/{request_id}", response_model=PrivacyRequestResponse)
def get_privacy_request(
    request_id: uuid.UUID,
    user_id: uuid.UUID = Depends(current_user_id),
    service: PrivacyService = Depends(get_privacy_service),
):
    request = service.get(user_id, request_id)
    return PrivacyRequestResponse(data=PrivacyRequestOut.from_request(request))
