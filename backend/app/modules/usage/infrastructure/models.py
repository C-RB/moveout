import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, FetchedValue, Numeric, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class CoverageEventRow(Base):
    __tablename__ = "evento_cobertura"

    evento_cobertura_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    usuario_id: Mapped[uuid.UUID]
    paquete_app: Mapped[str]
    inicio_intervalo: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fin_intervalo: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    estado_monitoreo: Mapped[str]
    motivo: Mapped[str | None]
    version_configuracion: Mapped[int]
    fecha_ocurrencia: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_recepcion: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=FetchedValue())


class EventoUsoRow(Base):
    __tablename__ = "evento_uso"

    evento_uso_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    usuario_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    paquete_app: Mapped[str] = mapped_column(Text)
    inicio_sesion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fin_sesion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_ocurrencia: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    segundos_uso: Mapped[Decimal] = mapped_column(Numeric)
    aperturas: Mapped[Decimal] = mapped_column(Numeric)
    version_configuracion: Mapped[Decimal] = mapped_column(Numeric)
    fecha_recepcion: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=FetchedValue())
    intervencion_local_id: Mapped[uuid.UUID | None]
    reconciliacion: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
