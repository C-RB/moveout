"""Registra cuándo se recibió el último evento de contexto activo (para el Ack)."""
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE contexto_activo ADD COLUMN fecha_recepcion timestamptz NOT NULL DEFAULT now()"
    )


def downgrade() -> None:
    raise NotImplementedError("El esquema no se revierte; recrear la base de datos.")
