from fastapi import Depends
from sqlalchemy.orm import Session

from app.modules.gamification.application.challenge_service import ChallengeService
from app.modules.gamification.application.progress_service import ProgressService
from app.modules.gamification.application.trophy_service import TrophyService
from app.modules.gamification.infrastructure.challenge_repository import SqlChallengeRepository
from app.modules.gamification.infrastructure.progress_repository import SqlProgressRepository
from app.modules.gamification.infrastructure.trophy_repository import SqlTrophyRepository
from app.shared.database import get_session


def get_trophy_service(session: Session = Depends(get_session)) -> TrophyService:
    return TrophyService(SqlTrophyRepository(session))


def get_challenge_service(session: Session = Depends(get_session)) -> ChallengeService:
    return ChallengeService(
        repositorio=SqlChallengeRepository(session),
        commit=session.commit,
        rollback=session.rollback,
    )


def get_progress_service(session: Session = Depends(get_session)) -> ProgressService:
    return ProgressService(
        progreso=SqlProgressRepository(session),
        desafios=SqlChallengeRepository(session),
        trofeos=SqlTrophyRepository(session),
        commit=session.commit,
        rollback=session.rollback,
    )
