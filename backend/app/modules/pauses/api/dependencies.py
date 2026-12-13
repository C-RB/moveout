import random

from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.exercises.infrastructure.context_repository import SqlContextRepository
from app.modules.exercises.infrastructure.exercise_repository import SqlExerciseRepository
from app.modules.exercises.infrastructure.preference_repository import SqlPreferenceRepository
from app.modules.pauses.application.exercise_selector import ExerciseSelector
from app.modules.pauses.application.pause_service import PauseService
from app.modules.pauses.infrastructure.intervention_reader import SqlInterventionReader
from app.modules.pauses.infrastructure.pause_repository import SqlPauseRepository
from app.shared.database import get_session


def get_pause_service(session: Session = Depends(get_session)) -> PauseService:
    preferences = SqlPreferenceRepository(session)
    selector = ExerciseSelector(
        SqlExerciseRepository(session),
        SqlContextRepository(session),
        preferences,
        random.choice,
    )
    return PauseService(
        SqlPauseRepository(session),
        SqlInterventionReader(session),
        selector,
        preferences,
        session.commit,
    )
