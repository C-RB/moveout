"""Conserva el evento original de #31 junto al acuse de operacion_idempotente."""
from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE evento_intervencion (
            usuario_id uuid NOT NULL,
            evento_id uuid NOT NULL,
            intervencion_id uuid NOT NULL,
            fecha_ocurrencia timestamptz NOT NULL,
            accion varchar(20) NOT NULL CHECK (accion IN
                ('ACCEPT_PAUSE', 'POSTPONE', 'IGNORE', 'CANCEL', 'LIMIT_APP')),
            nivel_aplicado varchar(20) CHECK (nivel_aplicado IN ('SUAVE', 'INSISTENCIA', 'LIMITACION')),
            PRIMARY KEY (usuario_id, evento_id),
            FOREIGN KEY (usuario_id, evento_id)
                REFERENCES operacion_idempotente (usuario_id, operacion_id) ON DELETE CASCADE,
            FOREIGN KEY (intervencion_id, usuario_id)
                REFERENCES intervencion (intervencion_id, usuario_id) ON DELETE CASCADE
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE evento_intervencion")
    op.execute("DELETE FROM operacion_idempotente WHERE tipo_operacion = 'INTERVENTION_EVENT'")
