"""Ordena consentimientos, reconcilia ubicación y conserva acuses de contexto."""
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    # La migración fija un límite histórico, no una recepción ficticia.
    op.execute("ALTER TABLE consentimiento ADD COLUMN fecha_recepcion timestamptz")
    op.execute("ALTER TABLE consentimiento ALTER COLUMN fecha_recepcion SET DEFAULT now()")
    op.execute("ALTER TABLE consentimiento ADD COLUMN fecha_limite timestamptz NOT NULL DEFAULT now()")
    op.execute("""
        CREATE VIEW consentimiento_aplicable AS
        SELECT *, least(fecha_evento, fecha_limite) AS fecha_efectiva
        FROM consentimiento
        WHERE estado_consentimiento = 'REVOKED' OR fecha_evento <= fecha_limite
    """)
    op.execute("""
        CREATE OR REPLACE VIEW consentimiento_vigente AS
        SELECT DISTINCT ON (usuario_id, codigo_finalidad)
               usuario_id, codigo_finalidad, version_texto, estado_consentimiento,
               fecha_evento, consentimiento_id
        FROM consentimiento_aplicable
        ORDER BY usuario_id, codigo_finalidad, fecha_efectiva DESC,
                 (estado_consentimiento = 'REVOKED') DESC, consentimiento_id DESC
    """)
    op.execute("""
        CREATE VIEW concesion_ubicacion AS
        SELECT c.usuario_id, min(c.fecha_efectiva) AS inicio
        FROM consentimiento_aplicable c
        WHERE c.codigo_finalidad = 'LOCATION' AND c.estado_consentimiento = 'GRANTED'
          AND NOT EXISTS (
              SELECT FROM consentimiento_aplicable r
              WHERE r.usuario_id = c.usuario_id AND r.codigo_finalidad = 'LOCATION'
                AND r.estado_consentimiento = 'REVOKED' AND r.fecha_efectiva >= c.fecha_efectiva
          )
        GROUP BY c.usuario_id
    """)
    op.execute("""
        CREATE FUNCTION incrementar_configuracion(usuario uuid) RETURNS void LANGUAGE sql AS $$
            INSERT INTO version_configuracion_usuario (usuario_id, version_configuracion)
            VALUES (usuario, 2)
            ON CONFLICT (usuario_id) DO UPDATE SET version_configuracion =
                version_configuracion_usuario.version_configuracion + 1
        $$
    """)
    op.execute("""
        ALTER TABLE operacion_idempotente ADD COLUMN huella bytea,
        ADD COLUMN huella_creacion_reconstruida boolean NOT NULL DEFAULT false
    """)
    op.execute("""
        CREATE FUNCTION huella_creacion_contexto(
            nombre text, icono text, automatica boolean, latitud double precision,
            longitud double precision, radio numeric, actividades text[]
        ) RETURNS bytea LANGUAGE sql IMMUTABLE AS $$
            SELECT sha256(convert_to(jsonb_build_array(
                nombre, icono, automatica, latitud::numeric(9,6), longitud::numeric(9,6),
                radio, actividades
            )::text, 'UTF8'))
        $$
    """)
    # Se conserva la representación persistida de la versión inicial.
    op.execute("""
        UPDATE operacion_idempotente o SET huella_creacion_reconstruida = true,
        huella = huella_creacion_contexto(
            c.nombre, c.icono, c.activacion_automatica, u.latitud, u.longitud, u.radio_metros,
            ARRAY(SELECT tipo_actividad FROM contexto_tipo_actividad
                  WHERE contexto_id = c.contexto_id ORDER BY tipo_actividad COLLATE "C")
        )
        FROM contexto c LEFT JOIN ubicacion u USING (contexto_id)
        WHERE o.tipo_operacion = 'CONTEXT_CREATE' AND o.usuario_id = c.usuario_id
          AND o.recurso_id = c.contexto_id AND c.version_registro = 1
    """)
    op.execute("""
        CREATE FUNCTION huella_contexto(evento uuid, contexto uuid, origen text, instante timestamptz)
        RETURNS bytea LANGUAGE sql IMMUTABLE AS $$
            SELECT sha256(uuid_send(evento) || COALESCE(uuid_send(contexto), ''::bytea)
                          || textsend(origen) || timestamptz_send(instante))
        $$
    """)
    # En 0003 la selección no reservaba el UUID. Solo la migración escribe las colisiones.
    op.execute("""
        CREATE TABLE acuse_contexto_0003 (
            usuario_id uuid NOT NULL,
            operacion_id uuid NOT NULL,
            fecha_recepcion timestamptz NOT NULL,
            huella bytea,
            PRIMARY KEY (usuario_id, operacion_id),
            FOREIGN KEY (usuario_id, operacion_id) REFERENCES operacion_idempotente ON DELETE CASCADE
        )
    """)
    op.execute("""
        WITH acuses AS (
            SELECT usuario_id, evento_id AS operacion_id, fecha_recepcion,
                   -- ON DELETE SET NULL hace ambiguo el contexto original.
                   CASE WHEN contexto_id IS NOT NULL
                        THEN huella_contexto(evento_id, contexto_id, origen, fecha_ocurrencia) END AS huella
            FROM contexto_activo
        ), registrados AS (
            INSERT INTO operacion_idempotente
                (usuario_id, operacion_id, tipo_operacion, recurso_id, fecha_creacion, huella)
            SELECT usuario_id, operacion_id, 'CONTEXT_EVENT', operacion_id, fecha_recepcion, huella
            FROM acuses ON CONFLICT (usuario_id, operacion_id) DO NOTHING
            RETURNING usuario_id, operacion_id
        )
        INSERT INTO acuse_contexto_0003
        SELECT a.* FROM acuses a LEFT JOIN registrados r USING (usuario_id, operacion_id)
        WHERE r.operacion_id IS NULL
    """)
    # UNION cuenta una sola vez a cada persona aunque cambien varios contextos y su selección.
    op.execute("""
        WITH desactivados AS (
            UPDATE contexto c SET activacion_automatica = false
            WHERE activacion_automatica AND NOT EXISTS (
                SELECT FROM concesion_ubicacion u WHERE u.usuario_id = c.usuario_id
            ) RETURNING usuario_id
        ), retiradas AS (
            DELETE FROM contexto_activo a WHERE origen = 'LOCATION' AND NOT EXISTS (
                SELECT FROM concesion_ubicacion u JOIN contexto c USING (usuario_id)
                WHERE u.usuario_id = a.usuario_id AND c.contexto_id = a.contexto_id
                  AND c.activacion_automatica AND a.fecha_ocurrencia > u.inicio
                  AND a.fecha_ocurrencia <= a.fecha_recepcion
            ) RETURNING usuario_id
        )
        SELECT incrementar_configuracion(usuario_id) FROM (
            SELECT usuario_id FROM desactivados UNION SELECT usuario_id FROM retiradas
        ) afectados
    """)


def downgrade() -> None:
    raise NotImplementedError("El esquema no admite retrocesos")
