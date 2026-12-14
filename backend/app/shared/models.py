import uuid

from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class IdempotentOperationRow(Base):
    """Respuesta guardada de operaciones reintentadas (POST con operation_id)."""

    __tablename__ = "operacion_idempotente"

    usuario_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    operacion_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    tipo_operacion: Mapped[str]
    recurso_id: Mapped[uuid.UUID]
