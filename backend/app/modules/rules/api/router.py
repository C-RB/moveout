import uuid

from fastapi import APIRouter, Depends, Query, Response

from app.modules.rules.api.dependencies import get_rule_service
from app.modules.rules.api.schemas import RuleInput, RuleListOut, RuleOut, RuleResponse
from app.modules.rules.application.rule_service import RuleService
from app.shared.auth import current_user_id
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.shared.schemas import PaginationOut

router = APIRouter()


@router.get("/rules", response_model=RuleListOut)
def list_rules(
    enabled: bool | None = None,
    cursor: str | None = None,
    limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
    user_id: uuid.UUID = Depends(current_user_id),
    service: RuleService = Depends(get_rule_service),
):
    page = service.list_rules(user_id, enabled, cursor, limit)
    return RuleListOut(
        data=[RuleOut.from_rule(rule) for rule in page.rules],
        pagination=PaginationOut.after(page.next_cursor),
    )


@router.post("/rules", response_model=RuleResponse, status_code=201)
def create_rule(
    body: RuleInput,
    response: Response,
    user_id: uuid.UUID = Depends(current_user_id),
    service: RuleService = Depends(get_rule_service),
):
    rule, created = service.create(user_id, body.operation_id, body.to_values())
    if not created:
        response.status_code = 200
    return RuleResponse(data=RuleOut.from_rule(rule))
