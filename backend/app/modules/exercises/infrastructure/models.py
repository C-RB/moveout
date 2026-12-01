"""Mapeo de las tablas que usa este módulo. El esquema lo define alembic/sql/."""
import uuid
from datetime import datetime

from sqlalchemy import Column, ForeignKey, String, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.database import Base


class ExercisePauseTypeRow(Base):
    __tablename__ = "ejercicio_tipo_pausa"

    ejercicio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ejercicio.ejercicio_id"), primary_key=True)
    tipo_pausa: Mapped[str] = mapped_column(String, primary_key=True)


class _OrderedTextRow:
    orden: Mapped[int] = mapped_column(primary_key=True)
    texto: Mapped[str] = mapped_column(Text)


class ExerciseStepRow(_OrderedTextRow, Base):
    __tablename__ = "ejercicio_paso"

    ejercicio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ejercicio.ejercicio_id"), primary_key=True)


class ExercisePrecautionRow(_OrderedTextRow, Base):
    __tablename__ = "ejercicio_precaucion"

    ejercicio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ejercicio.ejercicio_id"), primary_key=True)


class ExerciseStopSignalRow(_OrderedTextRow, Base):
    __tablename__ = "ejercicio_senal_detencion"

    ejercicio_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ejercicio.ejercicio_id"), primary_key=True)


class ExerciseRow(Base):
    __tablename__ = "ejercicio"

    ejercicio_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    nombre: Mapped[str]
    categoria: Mapped[str]
    dificultad: Mapped[int]
    requiere_camara: Mapped[bool]
    series: Mapped[int]
    repeticiones: Mapped[int | None]
    segundos_activos: Mapped[int | None]
    segundos_por_repeticion: Mapped[int | None]
    segundos_descanso: Mapped[int]
    espacio_requerido: Mapped[str]
    referencia_fuente: Mapped[str]
    ejercicio_alternativo_id: Mapped[uuid.UUID | None]
    publicado: Mapped[bool]

    tipos_pausa: Mapped[list[ExercisePauseTypeRow]] = relationship(lazy="selectin")
    pasos: Mapped[list[ExerciseStepRow]] = relationship(lazy="selectin", order_by=ExerciseStepRow.orden)
    precauciones: Mapped[list[ExercisePrecautionRow]] = relationship(
        lazy="selectin", order_by=ExercisePrecautionRow.orden
    )
    senales_detencion: Mapped[list[ExerciseStopSignalRow]] = relationship(
        lazy="selectin", order_by=ExerciseStopSignalRow.orden
    )


class PreferenceRow(Base):
    __tablename__ = "preferencia_ejercicio"

    usuario_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    ejercicio_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    series: Mapped[int | None]
    segundos_activos: Mapped[int | None]
    segundos_descanso: Mapped[int | None]
    excluido: Mapped[bool]
    fecha_actualizacion: Mapped[datetime]
    version_registro: Mapped[int]


preference_context = Table(
    "preferencia_ejercicio_contexto",
    Base.metadata,
    Column("usuario_id", primary_key=True, type_=PreferenceRow.usuario_id.type),
    Column("ejercicio_id", primary_key=True, type_=PreferenceRow.ejercicio_id.type),
    Column("contexto_id", primary_key=True, type_=PreferenceRow.usuario_id.type),
)

# Tablas de otro módulo: aquí solo se leen.
context_table = Table(
    "contexto",
    Base.metadata,
    Column("contexto_id", primary_key=True, type_=PreferenceRow.usuario_id.type),
    Column("usuario_id", type_=PreferenceRow.usuario_id.type),
)
context_activity_table = Table(
    "contexto_tipo_actividad",
    Base.metadata,
    Column("contexto_id", primary_key=True, type_=PreferenceRow.usuario_id.type),
    Column("tipo_actividad", String, primary_key=True),
)
