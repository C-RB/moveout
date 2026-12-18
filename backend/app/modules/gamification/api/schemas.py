import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.gamification.domain.entities import Challenge, Trophy
from app.shared.schemas import PaginationOut


class ProgressOut(BaseModel):
    current: int
    target: int


class TrophyOut(BaseModel):
    id: uuid.UUID
    name: str | None
    rarity: str
    secret: bool
    condition: str | None
    progress: ProgressOut | None
    unlocked: bool
    unlocked_at: datetime | None

    @classmethod
    def from_trophy(cls, trophy: Trophy) -> "TrophyOut":
        hidden = trophy.hidden
        return cls(
            id=trophy.id,
            name=None if hidden else trophy.name,
            rarity=trophy.rarity,
            secret=trophy.secret,
            condition=None if hidden else trophy.condition,
            progress=None if hidden else ProgressOut(current=trophy.current, target=trophy.target),
            unlocked=trophy.unlocked,
            unlocked_at=trophy.unlocked_at,
        )


class TrophyListOut(BaseModel):
    data: list[TrophyOut]
    pagination: PaginationOut


class ChallengePeriodOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    start: datetime = Field(alias="from")
    end: datetime = Field(alias="to")
    time_zone: str


class ChallengeProgressOut(BaseModel):
    current: int
    target: int
    details: dict


class ChallengeOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    condition: str
    period: ChallengePeriodOut
    progress: ChallengeProgressOut
    completed: bool
    completed_at: datetime | None

    @classmethod
    def from_challenge(cls, challenge: Challenge) -> "ChallengeOut":
        return cls(
            id=challenge.id,
            code=challenge.code,
            name=challenge.name,
            condition=challenge.condition,
            period=ChallengePeriodOut(
                start=challenge.period.start,
                end=challenge.period.end,
                time_zone=challenge.period.time_zone,
            ),
            progress=ChallengeProgressOut(
                current=challenge.current,
                target=challenge.target,
                details=challenge.details,
            ),
            completed=challenge.completed,
            completed_at=challenge.completed_at,
        )


class ChallengeListOut(BaseModel):
    data: list[ChallengeOut]
    pagination: PaginationOut


class GamificationProgressOut(BaseModel):
    current_streak_days: int
    best_streak_days: int
    forgiveness_available: bool
    consecutive_compliant_days_since_forgiveness: int
    active_challenge: ChallengeOut | None
    trophies_unlocked: int
    calculated_at: datetime

    @classmethod
    def from_progress(cls, progress) -> "GamificationProgressOut":
        return cls(
            current_streak_days=progress.current_streak_days,
            best_streak_days=progress.best_streak_days,
            forgiveness_available=progress.forgiveness_available,
            consecutive_compliant_days_since_forgiveness=(
                progress.consecutive_compliant_days_since_forgiveness
            ),
            active_challenge=(
                ChallengeOut.from_challenge(progress.active_challenge)
                if progress.active_challenge is not None else None
            ),
            trophies_unlocked=progress.trophies_unlocked,
            calculated_at=progress.calculated_at,
        )


class GamificationProgressResponse(BaseModel):
    data: GamificationProgressOut
