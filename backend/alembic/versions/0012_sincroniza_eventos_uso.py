from alembic import op

revision = "0012"
down_revision = "0011"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE limite_diario ADD COLUMN configuracion_vigente_desde timestamptz;
        ALTER TABLE configuracion ADD COLUMN zona_vigente_desde timestamptz;
        ALTER TABLE intervencion DROP CONSTRAINT intervencion_evento_uso_id_usuario_id_fkey,
                                 DROP CONSTRAINT intervencion_evento_uso_id_key;
        ALTER TABLE evento_uso DROP CONSTRAINT evento_uso_pkey,
                               DROP CONSTRAINT evento_uso_evento_uso_id_usuario_id_key,
                               ADD PRIMARY KEY (usuario_id, evento_uso_id),
                               ALTER COLUMN paquete_app TYPE text,
                               ALTER COLUMN segundos_uso TYPE numeric,
                               ALTER COLUMN aperturas TYPE numeric,
                               ALTER COLUMN version_configuracion TYPE numeric,
                               ADD COLUMN reconciliacion jsonb,
                               ADD CONSTRAINT evento_uso_segundos_enteros CHECK (
                                   segundos_uso >= 0 AND segundos_uso < 'Infinity'::numeric
                                   AND segundos_uso = trunc(segundos_uso)
                               ),
                               ADD CONSTRAINT evento_uso_aperturas_enteras CHECK (
                                   aperturas >= 0 AND aperturas < 'Infinity'::numeric AND aperturas = trunc(aperturas)
                               ),
                               ADD CONSTRAINT evento_uso_version_entera CHECK (
                                   version_configuracion >= 1 AND version_configuracion < 'Infinity'::numeric
                                   AND version_configuracion = trunc(version_configuracion)
                               );
        ALTER TABLE intervencion ADD UNIQUE (usuario_id, evento_uso_id),
            ADD FOREIGN KEY (usuario_id, evento_uso_id)
                REFERENCES evento_uso (usuario_id, evento_uso_id) ON DELETE CASCADE;
        CREATE UNIQUE INDEX evento_uso_local_reconciliado_idx
            ON evento_uso (usuario_id, intervencion_local_id)
            WHERE reconciliacion IS NOT NULL AND intervencion_local_id IS NOT NULL;
        CREATE INDEX evento_uso_local_idx ON evento_uso (usuario_id, intervencion_local_id)
            WHERE intervencion_local_id IS NOT NULL;
        CREATE INDEX evento_uso_fin_idx ON evento_uso (usuario_id, fin_sesion);
    """)


def downgrade() -> None:
    # La operación falla atómicamente si los datos nuevos no caben en el esquema antiguo.
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM evento_uso WHERE reconciliacion IS NOT NULL) THEN
                RAISE EXCEPTION 'No se puede revertir #25 sin perder reconciliaciones';
            END IF;
            IF EXISTS (SELECT 1 FROM limite_diario WHERE configuracion_vigente_desde IS NOT NULL) THEN
                RAISE EXCEPTION 'No se puede revertir #25 sin perder evidencia de vigencia del límite efectivo';
            END IF;
            IF EXISTS (SELECT 1 FROM configuracion WHERE zona_vigente_desde IS NOT NULL) THEN
                RAISE EXCEPTION 'No se puede revertir #25 sin perder evidencia de vigencia de la zona horaria efectiva';
            END IF;
        END $$;
        ALTER TABLE limite_diario DROP COLUMN configuracion_vigente_desde;
        ALTER TABLE configuracion DROP COLUMN zona_vigente_desde;
        ALTER TABLE intervencion DROP CONSTRAINT intervencion_usuario_id_evento_uso_id_fkey,
                                 DROP CONSTRAINT intervencion_usuario_id_evento_uso_id_key;
        DROP INDEX evento_uso_local_reconciliado_idx, evento_uso_local_idx, evento_uso_fin_idx;
        ALTER TABLE evento_uso DROP CONSTRAINT evento_uso_pkey,
                               DROP CONSTRAINT evento_uso_segundos_enteros,
                               DROP CONSTRAINT evento_uso_aperturas_enteras,
                               DROP CONSTRAINT evento_uso_version_entera,
                               DROP COLUMN reconciliacion,
                               ALTER COLUMN paquete_app TYPE varchar(255),
                               ALTER COLUMN segundos_uso TYPE integer,
                               ALTER COLUMN aperturas TYPE smallint,
                               ALTER COLUMN version_configuracion TYPE integer,
                               ADD PRIMARY KEY (evento_uso_id),
                               ADD UNIQUE (evento_uso_id, usuario_id);
        ALTER TABLE intervencion ADD UNIQUE (evento_uso_id),
            ADD FOREIGN KEY (evento_uso_id, usuario_id)
                REFERENCES evento_uso (evento_uso_id, usuario_id) ON DELETE CASCADE;
    """)
