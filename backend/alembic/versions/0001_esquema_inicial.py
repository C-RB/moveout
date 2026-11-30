"""Esquema completo del equipo (docs/db/revision_modelo.md)."""
from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None

SCHEMA_FILE = Path(__file__).resolve().parents[1] / "sql" / "0001_esquema_inicial.sql"


def upgrade() -> None:
    # El cursor del driver acepta el script completo con varias sentencias y funciones.
    with op.get_bind().connection.cursor() as cursor:
        cursor.execute(SCHEMA_FILE.read_text())


def downgrade() -> None:
    raise NotImplementedError("El esquema inicial no se revierte; recrear la base de datos.")
