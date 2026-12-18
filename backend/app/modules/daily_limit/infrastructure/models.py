import uuid
from datetime import datetime, time

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.database import Base


class DailyLimitAppRow(Base):
    __tablename__ = "limite_diario_app"

    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("limite_diario.usuario_id"), primary_key=True)
    paquete_app: Mapped[str] = mapped_column(primary_key=True)


class PendingLimitAppRow(Base):
    __tablename__ = "limite_diario_pendiente_app"

    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("limite_diario_pendiente.usuario_id"), primary_key=True
    )
    paquete_app: Mapped[str] = mapped_column(primary_key=True)


class PendingLimitRow(Base):
    __tablename__ = "limite_diario_pendiente"

    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("limite_diario.usuario_id"), primary_key=True)
    minutos_base: Mapped[int]
    hora_reinicio: Mapped[time]
    extensiones_habilitadas: Mapped[bool]
    max_extensiones_diarias: Mapped[int]
    vigente_desde: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    apps: Mapped[list[PendingLimitAppRow]] = relationship(
        lazy="selectin", order_by=PendingLimitAppRow.paquete_app
    )


class DailyLimitRow(Base):
    __tablename__ = "limite_diario"

    usuario_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    minutos_base: Mapped[int]
    hora_reinicio: Mapped[time]
    extensiones_habilitadas: Mapped[bool]
    max_extensiones_diarias: Mapped[int]
    fecha_actualizacion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version_registro: Mapped[int]
    configuracion_vigente_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    apps: Mapped[list[DailyLimitAppRow]] = relationship(lazy="selectin", order_by=DailyLimitAppRow.paquete_app)
    pending: Mapped[PendingLimitRow | None] = relationship(lazy="selectin")
