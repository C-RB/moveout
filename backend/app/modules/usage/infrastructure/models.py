"""Mapeo de la tabla de cobertura. El esquema lo define alembic/sql/."""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, FetchedValue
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
