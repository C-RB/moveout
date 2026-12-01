"""Mapeo de las tablas de trofeos. El esquema lo define alembic/sql/."""
import uuid
from datetime import datetime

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
