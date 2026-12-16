import uuid

from fastapi import APIRouter, Depends, Header, Query, Response

from app.modules.rules.api.dependencies import get_rule_service
from app.modules.rules.api.schemas import RuleInput, RuleListOut, RuleOut, RulePatch, RuleResponse
from app.modules.rules.application.rule_service import RuleService
from app.shared.auth import current_user_id
from app.shared.errors import ApiError
from app.shared.pagination import DEFAULT_LIMIT, MAX_LIMIT
from app.shared.schemas import PaginationOut

router = APIRouter()


def parse_if_match(if_match: str | None = Header(None)) -> int:
    version = (if_match or "").strip().strip('"')
    if not version.isdigit():
        raise ApiError(422, "VALIDATION_ERROR", [{"field": "If-Match", "issue": "required"}])
    return int(version)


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


@router.patch("/rules/{rule_id}", response_model=RuleResponse)
def patch_rule(
    rule_id: uuid.UUID,
    body: RulePatch,
    response: Response,
    expected_version: int = Depends(parse_if_match),
    user_id: uuid.UUID = Depends(current_user_id),
    service: RuleService = Depends(get_rule_service),
):
    rule = service.update(user_id, rule_id, body.to_changes(), expected_version)
    response.headers["ETag"] = f'"{rule.version}"'
    return RuleResponse(data=RuleOut.from_rule(rule))


@router.delete("/rules/{rule_id}", status_code=204)
def delete_rule(
    rule_id: uuid.UUID,
    expected_version: int = Depends(parse_if_match),
    user_id: uuid.UUID = Depends(current_user_id),
    service: RuleService = Depends(get_rule_service),
):
    service.delete(user_id, rule_id, expected_version)
