"""Corrige el tipo de pausa para caminar, las columnas de pausa y los estados de intervención."""
from alembic import op

revision = "0002"
down_revision = "0001"

# El tipo de pausa está referenciado por otras tablas: se crea el correcto y luego se reemplaza.
RENAME_PAUSE_TYPE = [
    "INSERT INTO tipo_pausa (tipo_pausa, nombre) VALUES ('CAMINAR_UNOS_PASOS', 'Caminar unos pasos')",
    *(
        f"UPDATE {table} SET tipo_pausa = 'CAMINAR_UNOS_PASOS' WHERE tipo_pausa = 'CAMINAR_PASOS'"
        for table in ("ejercicio_tipo_pausa", "pausa", "giro_ruleta")
    ),
    "DELETE FROM tipo_pausa WHERE tipo_pausa = 'CAMINAR_PASOS'",
]

ADD_PAUSE_COLUMNS = [
    """ALTER TABLE pausa
         ADD COLUMN pausa_local_id uuid NOT NULL,
         ADD COLUMN version_configuracion integer NOT NULL CHECK (version_configuracion >= 1),
         ADD CONSTRAINT pausa_local_unica UNIQUE (usuario_id, pausa_local_id)""",
]

FIX_INTERVENTION_STATES = [
    """ALTER TABLE intervencion
         DROP CONSTRAINT intervencion_estado_intervencion_check,
         DROP CONSTRAINT intervencion_check1""",
    "UPDATE intervencion SET estado_intervencion = 'LIMITED' WHERE estado_intervencion = 'APP_LIMITED'",
    """ALTER TABLE intervencion
         ADD CONSTRAINT intervencion_estado_valido CHECK (estado_intervencion IN
           ('PENDING', 'POSTPONED', 'PAUSE_ACCEPTED', 'PAUSE_COMPLETED', 'IGNORED',
            'CANCELLED', 'LIMITED', 'PRIZE_ACCEPTED')),
         ADD CONSTRAINT intervencion_limitada_con_fecha
           CHECK (estado_intervencion <> 'LIMITED' OR limitada_hasta IS NOT NULL)""",
]


def upgrade() -> None:
    for statement in RENAME_PAUSE_TYPE + ADD_PAUSE_COLUMNS + FIX_INTERVENTION_STATES:
        op.execute(statement)


def downgrade() -> None:
    raise NotImplementedError("Corrección de errores: no se revierte.")
