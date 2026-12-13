from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.metrics.application.metrics_service import MetricsService
from app.modules.metrics.infrastructure.metrics_repository import SqlMetricsRepository
from app.shared.database import get_session


def get_metrics_service(session: Session = Depends(get_session)) -> MetricsService:
    return MetricsService(SqlMetricsRepository(session))
