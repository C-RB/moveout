import uuid
from datetime import date, datetime

from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class TrophyRow(Base):
    __tablename__ = "definicion_trofeo"

    trofeo_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    nombre: Mapped[str]
    rareza: Mapped[str]
    secreto: Mapped[bool]
    condicion: Mapped[str]
    meta: Mapped[int]


class UserTrophyRow(Base):
    __tablename__ = "trofeo_usuario"

    usuario_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    trofeo_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    avance_actual: Mapped[int]
    fecha_desbloqueo: Mapped[datetime | None]


class ChallengeDefinitionRow(Base):
    __tablename__ = "definicion_desafio"

    codigo_desafio: Mapped[str] = mapped_column(primary_key=True)
    nombre: Mapped[str]
    condicion: Mapped[str]
    meta: Mapped[int]


class WeeklyChallengeRow(Base):
    __tablename__ = "desafio_semanal"

    desafio_semanal_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    usuario_id: Mapped[uuid.UUID]
    codigo_desafio: Mapped[str]
    semana_inicio: Mapped[date]
    avance_actual: Mapped[int]
    completado: Mapped[bool]
    fecha_completado: Mapped[datetime | None]
