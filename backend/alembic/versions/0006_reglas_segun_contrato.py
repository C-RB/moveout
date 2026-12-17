"""Alinea los parámetros de las reglas con los contratos #21 a #24 (Anexo A.3)."""
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade() -> None:
    # FREQUENT_USE mide la ventana en minutos y su máximo es de uso acumulado, no de sesión.
    # La tabla aún no tiene filas, pero la conversión deja la migración correcta si las hubiera.
    op.execute("ALTER TABLE regla DROP CONSTRAINT regla_check")
    op.execute("ALTER TABLE regla RENAME COLUMN ventana_horas TO minutos_ventana")
    op.execute("ALTER TABLE regla ADD COLUMN minutos_uso_maximo smallint")
    op.execute("""
        UPDATE regla SET minutos_ventana = minutos_ventana * 60,
                         minutos_uso_maximo = minutos_maximos,
                         minutos_maximos = NULL
        WHERE tipo_regla = 'FREQUENT_USE'
    """)
    # Cada tipo exige sus parámetros y prohíbe los del otro. LONG_SESSION admite descanso 0.
    # COALESCE evita que un parámetro nulo vuelva NULL la condición: un CHECK nulo se acepta.
    op.execute("""
        ALTER TABLE regla ADD CONSTRAINT regla_parametros_por_tipo CHECK (
          (tipo_regla = 'LONG_SESSION'
             AND COALESCE(minutos_maximos > 0 AND minutos_descanso >= 0, false)
             AND minutos_uso_maximo IS NULL AND minutos_ventana IS NULL)
          OR
          (tipo_regla = 'FREQUENT_USE'
             AND COALESCE(minutos_uso_maximo > 0 AND minutos_ventana > 0, false)
             AND minutos_maximos IS NULL AND minutos_descanso IS NULL)
        )
    """)


def downgrade() -> None:
    raise NotImplementedError("El esquema no se revierte; recrear la base de datos.")
