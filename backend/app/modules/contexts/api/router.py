import uuid

from fastapi import APIRouter, Depends, Header, Query, Response

from app.modules.contexts.api.dependencies import get_context_service
from app.modules.contexts.api.schemas import (
    ActiveContextOut,
    ActiveContextResponse,
    ContextEventIn,
    ContextInput,
    ContextListOut,
    ContextOut,
    ContextPatch,
    ContextResponse,
)
from app.modules.contexts.application.context_service import ContextService
from app.shared.auth import current_user_id
from app.shared.errors import ApiError
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.shared.schemas import AckOut, AckResponse, PaginationOut

router = APIRouter()


def parse_if_match(if_match: str | None = Header(None)) -> int:
    version = (if_match or "").strip().strip('"')
    if not version.isdigit():
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "If-Match", "issue": "required"}])
    return int(version)


@router.get("/contexts", response_model=ContextListOut)
def list_contexts(
    cursor: str | None = None,
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    user_id: uuid.UUID = Depends(current_user_id),
    service: ContextService = Depends(get_context_service),
):
    page = service.list_contexts(user_id, cursor, limit)
    return ContextListOut(
        data=[ContextOut.from_context(context) for context in page.contexts],
        pagination=PaginationOut.after(page.next_cursor),
    )


@router.post("/contexts", response_model=ContextResponse, status_code=201)
def create_context(
    body: ContextInput,
    response: Response,
    user_id: uuid.UUID = Depends(current_user_id),
    service: ContextService = Depends(get_context_service),
):
    context, created = service.create(user_id, body.operation_id, body.to_values())
    if not created:
        response.status_code = 200
    return ContextResponse(data=ContextOut.from_context(context))


@router.patch("/contexts/{context_id}", response_model=ContextResponse)
def patch_context(
    context_id: uuid.UUID,
    body: ContextPatch,
    expected_version: int = Depends(parse_if_match),
    user_id: uuid.UUID = Depends(current_user_id),
    service: ContextService = Depends(get_context_service),
):
    context = service.update(user_id, context_id, body.to_changes(), expected_version)
    return ContextResponse(data=ContextOut.from_context(context))


@router.delete("/contexts/{context_id}", status_code=204)
def delete_context(
    context_id: uuid.UUID,
    expected_version: int = Depends(parse_if_match),
    user_id: uuid.UUID = Depends(current_user_id),
    service: ContextService = Depends(get_context_service),
):
    service.delete(user_id, context_id, expected_version)


@router.get("/me/active-context", response_model=ActiveContextResponse)
def get_active_context(
    user_id: uuid.UUID = Depends(current_user_id),
    service: ContextService = Depends(get_context_service),
):
    active = service.active_context(user_id)
    return ActiveContextResponse(
        data=ActiveContextOut(
            context_id=active.context_id,
            source=active.source,
            occurred_at=active.occurred_at,
        )
    )


@router.post("/me/active-context/events", response_model=AckResponse)
def register_context_event(
    body: ContextEventIn,
    user_id: uuid.UUID = Depends(current_user_id),
    service: ContextService = Depends(get_context_service),
):
    ack = service.register_event(body.to_event(user_id))
    return AckResponse(data=AckOut.from_acknowledgement(ack))
