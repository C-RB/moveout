import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.modules.metrics.api.dependencies import get_metrics_service
from app.modules.metrics.api.schemas import (
    MetricsGroupOut,
    MetricsOut,
    MetricsResponse,
    MetricsSummaryOut,
)
from app.modules.metrics.application.metrics_service import MetricsService, validate_range
from app.shared.auth import current_user_id
from app.shared.schemas import Instant

router = APIRouter()

FromQuery = Annotated[Instant, Query(alias="from")]
ToQuery = Annotated[Instant, Query(alias="to")]


@router.get("/metrics", response_model=MetricsResponse)
def get_metrics(
    started_from: FromQuery,
    started_before: ToQuery,
    group_by: Literal["DAY", "APP"] | None = None,
    user_id: uuid.UUID = Depends(current_user_id),
    service: MetricsService = Depends(get_metrics_service),
):
    validate_range(started_from, started_before)
    summary, groups = service.list_metrics(user_id, started_from, started_before, group_by)
    return MetricsResponse(
        data=MetricsSummaryOut(
            summary=MetricsOut.from_metrics(summary),
            groups=[MetricsGroupOut.from_group(group) for group in groups],
        )
    )
