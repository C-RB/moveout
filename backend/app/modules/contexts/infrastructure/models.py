import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.database import Base


class ContextLocationRow(Base):
    __tablename__ = "ubicacion"

    contexto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contexto.contexto_id"), primary_key=True)
    latitud: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    longitud: Mapped[Decimal] = mapped_column(Numeric(9, 6))
    radio_metros: Mapped[int]


class ContextActivityRow(Base):
    __tablename__ = "contexto_tipo_actividad"

    contexto_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contexto.contexto_id"), primary_key=True)
    tipo_actividad: Mapped[str] = mapped_column(primary_key=True)


class ContextRow(Base):
    __tablename__ = "contexto"

    contexto_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    usuario_id: Mapped[uuid.UUID]
    nombre: Mapped[str]
    icono: Mapped[str]
    activacion_automatica: Mapped[bool]
    fecha_actualizacion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    version_registro: Mapped[int]

    ubicacion: Mapped[ContextLocationRow | None] = relationship(lazy="selectin")
    tipos_actividad: Mapped[list[ContextActivityRow]] = relationship(
        lazy="selectin", order_by=ContextActivityRow.tipo_actividad
    )


class ActiveContextRow(Base):
    __tablename__ = "contexto_activo"

    usuario_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    contexto_id: Mapped[uuid.UUID | None]
    origen: Mapped[str]
    evento_id: Mapped[uuid.UUID]
    fecha_ocurrencia: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_recepcion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
