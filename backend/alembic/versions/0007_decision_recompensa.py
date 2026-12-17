"""Guarda cada decisión de recompensa (RewardDecision, #40), también las que no conceden minutos.

`recompensa` solo tiene los premios concedidos. Para responder igual en un reintento y listar
`intervention.reward_decisions`, también hay que guardar los rechazos (p. ej. DAILY_CAP).
La comparten la ruleta (#40) y las pausas calificables (+5).
"""
from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE decision_recompensa (
          decision_recompensa_id uuid PRIMARY KEY,
          usuario_id             uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
          -- Una pausa manual no tiene intervención.
          intervencion_id        uuid,
          giro_ruleta_id         uuid UNIQUE REFERENCES giro_ruleta ON DELETE CASCADE,
          pausa_id               uuid UNIQUE REFERENCES pausa ON DELETE CASCADE,
          motivo                 varchar(20) NOT NULL CHECK (motivo IN
                                   ('GRANTED', 'DAILY_CAP', 'NOT_ELIGIBLE', 'DUPLICATE', 'PENDING_DEPENDENCY')),
          recompensa_id          uuid UNIQUE REFERENCES recompensa ON DELETE CASCADE,
          fecha_decision         timestamptz NOT NULL DEFAULT now(),
          FOREIGN KEY (intervencion_id, usuario_id) REFERENCES intervencion (intervencion_id, usuario_id)
            ON DELETE CASCADE,
          -- Una causa (un giro o una pausa) tiene una sola decisión.
          CONSTRAINT decision_recompensa_un_origen CHECK (num_nonnulls(giro_ruleta_id, pausa_id) = 1),
          -- Solo una decisión concedida lleva recompensa (granted = motivo GRANTED).
          CONSTRAINT decision_recompensa_concedida_con_recompensa
            CHECK ((motivo = 'GRANTED') = (recompensa_id IS NOT NULL))
        )
    """)
    op.execute(
        "CREATE INDEX decision_recompensa_intervencion_idx "
        "ON decision_recompensa (intervencion_id, fecha_decision)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE decision_recompensa")
