import uuid
from collections.abc import Iterator

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.shared.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


def bloquear_usuario(session: Session, user_id: uuid.UUID) -> None:
    session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(user_id), 0))))
