"""Publica la finalidad opcional para activar contextos por ubicación."""
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    op.execute("""
        INSERT INTO finalidad (codigo_finalidad, opcional)
        VALUES ('LOCATION', true)
        ON CONFLICT (codigo_finalidad) DO NOTHING
    """)
    op.execute("""
        INSERT INTO finalidad_version (codigo_finalidad, version_texto, texto, duracion)
        VALUES ('LOCATION', '2026-12-17',
                'Si lo autorizas, MoveOut usa las coordenadas de tus contextos para activar automáticamente el contexto correspondiente. Puedes retirar el permiso y seguir seleccionándolo manualmente.',
                'Mientras exista el contexto asociado')
        ON CONFLICT (codigo_finalidad, version_texto) DO NOTHING
    """)
    op.execute("""
        INSERT INTO finalidad_version_tipo_dato (codigo_finalidad, version_texto, tipo_dato)
        VALUES ('LOCATION', '2026-12-17', 'Coordenadas de contexto')
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    raise NotImplementedError("Las versiones de consentimiento se conservan para auditoría.")
