import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, FetchedValue, String, Table, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class PauseRow(Base):
    __tablename__ = "pausa"

    pausa_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    usuario_id: Mapped[uuid.UUID]
    pausa_local_id: Mapped[uuid.UUID]
    ejercicio_id: Mapped[uuid.UUID]
    intervencion_id: Mapped[uuid.UUID | None]
    giro_ruleta_id: Mapped[uuid.UUID | None]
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


class ResultadoPausaRow(Base):
    __tablename__ = "resultado_pausa"

    resultado_pausa_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    pausa_id: Mapped[uuid.UUID]
    metodo: Mapped[str]
    desenlace_pausa: Mapped[str]
    repeticiones_contadas: Mapped[int]
    series_completadas: Mapped[int]
    segundos_activos: Mapped[int]
    actividad_cumplida: Mapped[bool]
    fecha_ocurrencia: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_recepcion: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=FetchedValue())


# De otro módulo: solo lectura.
intervention_table = Table(
    "intervencion",
    Base.metadata,
    Column("intervencion_id", Uuid, primary_key=True),
    Column("usuario_id", Uuid),
    Column("estado_intervencion", String),
)
