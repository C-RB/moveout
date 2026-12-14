import uuid
from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class PrivacyRequestRow(Base):
    __tablename__ = "solicitud_privacidad"

    solicitud_privacidad_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    usuario_id: Mapped[uuid.UUID | None]
    tipo_solicitud: Mapped[str]
    estado_solicitud: Mapped[str]
    detalles: Mapped[str | None]
    correo_nuevo: Mapped[str | None]
    nombre_nuevo: Mapped[str | None]
    url_descarga: Mapped[str | None]
    fecha_expiracion_descarga: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fecha_solicitud: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_completado: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
