"""Siembra el catálogo canónico de los cinco desafíos semanales (#45, RF-35).

Conserva filas coincidentes y aborta la migración completa si algún código existente
diverge en nombre, condición o meta. El downgrade revierte solo la revisión de
Alembic: conserva definiciones, asignaciones y progreso (DEC-045-018).
"""
import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"

DEFINICIONES = (
    (
        "HIDRA_SCROLL",
        "La Hidra del Scroll",
        "Superar 3 impulsos de uso durante la semana, uno en la mañana, uno en la tarde y "
        "uno en la noche. Un impulso se supera al completar una pausa vinculada a la "
        "intervención.",
        3,
    ),
    (
        "SEMANA_EN_MOVIMIENTO",
        "Semana en movimiento",
        "Completar 5 pausas activas durante la semana en al menos 3 días distintos.",
        5,
    ),
    (
        "SIN_APLAZAR",
        "Sin aplazar",
        "Completar 3 pausas propuestas por intervenciones que no se hayan aplazado.",
        3,
    ),
    (
        "VARIEDAD_EN_MOVIMIENTO",
        "Variedad en movimiento",
        "Completar durante la semana pausas de al menos 3 tipos distintos de la ruleta.",
        3,
    ),
    (
        "OBJETIVO_CONSCIENTE",
        "Objetivo consciente",
        "Cumplir el objetivo diario de bienestar en al menos 4 días de la semana.",
        4,
    ),
)


def upgrade() -> None:
    conexion = op.get_bind()
    faltantes = []
    for codigo, nombre, condicion, meta in DEFINICIONES:
        existente = conexion.execute(
            sa.text(
                """SELECT nombre, condicion, meta FROM definicion_desafio
                    WHERE codigo_desafio = :codigo"""
            ),
            {"codigo": codigo},
        ).one_or_none()
        if existente is not None and tuple(existente) != (nombre, condicion, meta):
            raise RuntimeError(
                f"El desafío {codigo} ya existe con valores distintos; "
                "no se sobrescribe el catálogo."
            )
        if existente is None:
            faltantes.append(
                {"codigo": codigo, "nombre": nombre, "condicion": condicion, "meta": meta}
            )
    if faltantes:
        conexion.execute(
            sa.text(
                """INSERT INTO definicion_desafio (codigo_desafio, nombre, condicion, meta)
                   VALUES (:codigo, :nombre, :condicion, :meta)"""
            ),
            faltantes,
        )


def downgrade() -> None:
    # DEC-045-018: volver a 0012 no elimina catálogo, asignaciones ni progreso.
    pass
