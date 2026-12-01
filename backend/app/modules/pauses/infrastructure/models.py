import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, String, Table, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class PauseRow(Base):
    __tablename__ = "pausa"

    pausa_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    usuario_id: Mapped[uuid.UUID]
    pausa_local_id: Mapped[uuid.UUID]
    ejercicio_id: Mapped[uuid.UUID]
    intervencion_id: Mapped[uuid.UUID | None]
    contexto_id: Mapped[uuid.UUID | None]
    origen: Mapped[str]
    tipo_pausa: Mapped[str]
    metodo_verificacion: Mapped[str]
    version_configuracion: Mapped[int]
    estado_pausa: Mapped[str]
    fecha_inicio: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    series_efectivas: Mapped[int]
    repeticiones_efectivas: Mapped[int | None]
    segundos_activos_efectivos: Mapped[int | None]
    segundos_descanso_efectivos: Mapped[int]
    duracion_estimada_segundos: Mapped[int]


class IdempotentOperationRow(Base):
    __tablename__ = "operacion_idempotente"

    usuario_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    operacion_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    tipo_operacion: Mapped[str]
    recurso_id: Mapped[uuid.UUID]


# De otro módulo: solo lectura.
intervention_table = Table(
    "intervencion",
    Base.metadata,
    Column("intervencion_id", Uuid, primary_key=True),
    Column("usuario_id", Uuid),
    Column("estado_intervencion", String),
)
