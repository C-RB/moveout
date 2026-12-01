import uuid

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.modules.gamification.domain.entities import Trophy
from app.modules.gamification.infrastructure.models import TrophyRow, UserTrophyRow


def _to_entity(row: TrophyRow, progress: UserTrophyRow | None) -> Trophy:
    return Trophy(
        id=row.trofeo_id,
        name=row.nombre,
        rarity=row.rareza,
        secret=row.secreto,
        condition=row.condicion,
        target=row.meta,
        current=min(progress.avance_actual, row.meta) if progress else 0,
        unlocked_at=progress.fecha_desbloqueo if progress else None,
    )


class SqlTrophyRepository:
    def __init__(self, session: Session):
        self._session = session

    def find(
        self, user_id: uuid.UUID, unlocked: bool | None, after_id: uuid.UUID | None, limit: int
    ) -> list[Trophy]:
        # Unión externa: un trofeo sin avance también se muestra.
        query = select(TrophyRow, UserTrophyRow).outerjoin(
            UserTrophyRow,
            and_(
                UserTrophyRow.trofeo_id == TrophyRow.trofeo_id,
                UserTrophyRow.usuario_id == user_id,
            ),
        )
        if unlocked is True:
            query = query.where(UserTrophyRow.fecha_desbloqueo.is_not(None))
        if unlocked is False:
            query = query.where(UserTrophyRow.fecha_desbloqueo.is_(None))
        if after_id is not None:
            query = query.where(TrophyRow.trofeo_id > after_id)

        query = query.order_by(TrophyRow.trofeo_id).limit(limit)
        return [_to_entity(row, progress) for row, progress in self._session.execute(query)]
