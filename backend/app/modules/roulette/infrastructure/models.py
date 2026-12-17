import uuid
from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class SpinRow(Base):
    __tablename__ = "giro_ruleta"

    giro_ruleta_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    intervencion_id: Mapped[uuid.UUID]
    numero_giro: Mapped[int]
    multiplicador: Mapped[int]
    tipo_resultado: Mapped[str]
    tipo_pausa: Mapped[str | None]
    minutos_premio: Mapped[int | None]
    fecha_ocurrencia: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_validacion: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    aceptado: Mapped[bool]
    descartado: Mapped[bool]
