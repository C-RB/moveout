"""Ensambla los casos de uso con sus implementaciones SQL."""
from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.exercises.application.catalog_service import CatalogService
from app.modules.exercises.application.preference_service import PreferenceService
from app.modules.exercises.infrastructure.context_repository import SqlContextRepository
from app.modules.exercises.infrastructure.exercise_repository import SqlExerciseRepository
from app.modules.exercises.infrastructure.preference_repository import SqlPreferenceRepository
from app.shared.database import get_session


def get_catalog_service(session: Session = Depends(get_session)) -> CatalogService:
    return CatalogService(
        SqlExerciseRepository(session),
        SqlContextRepository(session),
        SqlPreferenceRepository(session),
    )


def get_preference_service(
    session: Session = Depends(get_session),
    catalog: CatalogService = Depends(get_catalog_service),
) -> PreferenceService:
    return PreferenceService(
        catalog,
        SqlContextRepository(session),
        SqlPreferenceRepository(session),
        session.commit,
    )
