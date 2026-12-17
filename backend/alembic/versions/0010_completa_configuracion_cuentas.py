"""Completa las preferencias de cuentas anteriores al módulo de perfiles."""
from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade() -> None:
    # Las cuentas anteriores usaban la zona predeterminada de MoveOut.
    op.execute("""
        INSERT INTO configuracion (usuario_id, zona_horaria)
        SELECT usuario_id, 'America/Santiago' FROM usuario
        ON CONFLICT (usuario_id) DO NOTHING
    """)
    op.execute("""
        INSERT INTO version_configuracion_usuario (usuario_id)
        SELECT usuario_id FROM usuario
        ON CONFLICT (usuario_id) DO NOTHING
    """)


def downgrade() -> None:
    raise NotImplementedError("Se conservan las preferencias de las cuentas.")
