import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.database import Base


class RuleAppRow(Base):
    __tablename__ = "regla_app"

    regla_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("regla.regla_id"), primary_key=True)
    paquete_app: Mapped[str] = mapped_column(primary_key=True)


class RuleRow(Base):
    __tablename__ = "regla"

    regla_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    usuario_id: Mapped[uuid.UUID]
    tipo_regla: Mapped[str]
    habilitada: Mapped[bool]
    minutos_maximos: Mapped[int | None]
    minutos_descanso: Mapped[int | None]
    minutos_uso_maximo: Mapped[int | None]
    minutos_ventana: Mapped[int | None]
    fecha_eliminacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fecha_actualizacion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version_registro: Mapped[int]

    apps: Mapped[list[RuleAppRow]] = relationship(lazy="selectin", order_by=RuleAppRow.paquete_app)
