import uuid
from datetime import datetime

from sqlalchemy import DateTime, FetchedValue
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class EventoEntregaRow(Base):
    __tablename__ = "evento_entrega"

    evento_entrega_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    intervencion_id: Mapped[uuid.UUID]
    canal: Mapped[str]
    desenlace_entrega: Mapped[str]
    nivel_solicitado: Mapped[str]
    nivel_aplicado: Mapped[str]
    motivo: Mapped[str | None]
    fecha_ocurrencia: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_recepcion: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=FetchedValue())
