import random

from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.daily_limit.api.dependencies import get_daily_quota
from app.modules.daily_limit.infrastructure.daily_limit_repository import SqlDailyLimitRepository
from app.modules.exercises.infrastructure.context_repository import SqlContextRepository
from app.modules.exercises.infrastructure.exercise_repository import SqlExerciseRepository
from app.modules.exercises.infrastructure.preference_repository import SqlPreferenceRepository
from app.modules.pauses.application.exercise_selector import ExerciseSelector
from app.modules.pauses.application.pause_service import PauseService
from app.modules.pauses.application.servicio_resultados import ServicioResultados
from app.modules.pauses.infrastructure.cupo_diario import CupoDiarioCompartido
from app.modules.pauses.infrastructure.intervention_reader import SqlInterventionReader
from app.modules.pauses.infrastructure.lector_giros import LectorSqlGiros
from app.modules.pauses.infrastructure.pause_repository import SqlPauseRepository
from app.modules.pauses.infrastructure.repositorio_recompensas import RepositorioSqlRecompensas
from app.modules.pauses.infrastructure.repositorio_resultados import RepositorioSqlResultados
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
        LectorSqlGiros(session),
        session.commit,
    )


def obtener_servicio_resultados(session: Session = Depends(get_session)) -> ServicioResultados:
    return ServicioResultados(
        SqlPauseRepository(session),
        RepositorioSqlResultados(session),
        RepositorioSqlRecompensas(session),
        CupoDiarioCompartido(get_daily_quota(session), SqlDailyLimitRepository(session)),
        session.commit,
    )
