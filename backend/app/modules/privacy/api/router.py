import uuid

from fastapi import APIRouter, Depends

from app.modules.privacy.api.dependencies import get_consent_service, get_notice_service, get_privacy_service
from app.modules.privacy.api.schemas import (
    ConsentEventIn, ConsentEventResponse, ConsentListResponse, ConsentResult, ConsentState,
    NoticesOut, NoticesResponse, PrivacyRequestIn, PrivacyRequestOut, PrivacyRequestResponse,
)
from app.modules.privacy.application.consent_service import ConsentService
from app.modules.privacy.application.notice_service import NoticeService
from app.modules.privacy.application.privacy_service import PrivacyService
from app.modules.privacy.domain.entities import ConsentEvent
from app.shared.auth import current_user_id
from app.shared.schemas import AckOut

router = APIRouter()


@router.get("/privacy/notices", response_model=NoticesResponse)
def consultar_avisos(
    service: NoticeService = Depends(get_notice_service),
):
    return NoticesResponse(data=NoticesOut.from_notices(service.avisos()))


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


@router.get("/me/consents", response_model=ConsentListResponse)
def consultar_consentimientos(
    user_id: uuid.UUID = Depends(current_user_id),
    service: ConsentService = Depends(get_consent_service),
):
    return ConsentListResponse(data=[
        ConsentState.model_validate(evento, from_attributes=True)
        for evento in service.vigentes(user_id)
    ])


@router.post("/me/consents/events", response_model=ConsentEventResponse)
def registrar_consentimiento(
    body: ConsentEventIn,
    user_id: uuid.UUID = Depends(current_user_id),
    service: ConsentService = Depends(get_consent_service),
):
    ack, estado = service.registrar(ConsentEvent(user_id=user_id, **body.model_dump()))
    return ConsentEventResponse(data=ConsentResult(
        ack=AckOut.from_acknowledgement(ack), effective_state=estado
    ))
