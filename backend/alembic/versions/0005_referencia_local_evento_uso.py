"""Conserva la referencia local opcional en el historial de uso."""
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.execute("ALTER TABLE evento_uso ADD COLUMN intervencion_local_id uuid")


def downgrade() -> None:
    raise NotImplementedError("El esquema no se revierte; recrear la base de datos.")
