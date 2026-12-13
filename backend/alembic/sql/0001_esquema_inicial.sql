-- =====================================================================
-- MoveOut: esquema inicial.
-- PK = <tabla>_id y las FK conservan ese nombre; fecha_* son instantes y dia_* días calendario.
-- Los valores de enumeración son los de la API. Los datos de cada usuario se borran en cascada.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Catálogos pequeños
-- ---------------------------------------------------------------------

CREATE TABLE tipo_actividad (
  tipo_actividad varchar(30) PRIMARY KEY,
  nombre         varchar(60) NOT NULL
);

CREATE TABLE tipo_pausa (
  tipo_pausa varchar(30) PRIMARY KEY,
  nombre     varchar(60) NOT NULL
);

INSERT INTO tipo_actividad (tipo_actividad, nombre) VALUES
  ('ESTIRAMIENTO',    'Estiramientos'),
  ('EJERCICIO_CORTO', 'Ejercicios cortos'),
  ('BAJO_IMPACTO',    'Bajo impacto'),
  ('DESCANSO_OCULAR', 'Descanso ocular'),
  ('CAMINATA',        'Caminata');

INSERT INTO tipo_pausa (tipo_pausa, nombre) VALUES
  ('ESTIRAMIENTO_RAPIDO', 'Estiramiento rápido'),
  ('RESET_POSTURA',       'Reset de postura'),
  ('PAUSA_OCULAR',        'Pausa ocular'),
  ('CAMINAR_PASOS',       'Caminar unos pasos'),
  ('BAJO_IMPACTO',        'Bajo impacto'),
  ('EJERCICIOS_CORTOS',   'Ejercicios cortos');


-- ---------------------------------------------------------------------
-- 2. Triggers reutilizables
-- ---------------------------------------------------------------------

-- Sube la versión (If-Match) y la fecha en cada UPDATE.
CREATE FUNCTION tocar_registro() RETURNS trigger AS $$
BEGIN
  NEW.version_registro    := OLD.version_registro + 1;
  NEW.fecha_actualizacion := now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- ---------------------------------------------------------------------
-- 3. Cuenta, sesión y términos
-- ---------------------------------------------------------------------

CREATE TABLE usuario (
  usuario_id          uuid PRIMARY KEY,
  email               varchar(254) NOT NULL UNIQUE,
  password_hash       varchar(255) NOT NULL,
  nombre_completo     varchar(100),
  fecha_registro      timestamptz  NOT NULL DEFAULT now(),
  fecha_actualizacion timestamptz  NOT NULL DEFAULT now(),
  version_registro    integer      NOT NULL DEFAULT 1,
  CHECK (email = lower(btrim(email)) AND position('@' IN email) > 1),
  CHECK (nombre_completo IS NULL OR char_length(btrim(nombre_completo)) BETWEEN 1 AND 100)
);

-- Cada renovación crea una sesión nueva en la misma familia.
CREATE TABLE sesion (
  sesion_id             uuid PRIMARY KEY,
  usuario_id            uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  familia_sesion_id     uuid NOT NULL,
  token_renovacion_hash varchar(255) NOT NULL UNIQUE,
  fecha_creacion        timestamptz NOT NULL DEFAULT now(),
  fecha_expiracion      timestamptz NOT NULL,
  fecha_revocacion      timestamptz,
  CHECK (fecha_expiracion > fecha_creacion),
  CHECK (fecha_expiracion <= fecha_creacion + interval '30 days')
);

CREATE TABLE token_restablecimiento_password (
  token_restablecimiento_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  usuario_id                uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  token_hash                varchar(255) NOT NULL UNIQUE,
  fecha_creacion            timestamptz NOT NULL DEFAULT now(),
  fecha_expiracion          timestamptz NOT NULL,
  fecha_uso                 timestamptz,
  CHECK (fecha_expiracion > fecha_creacion),
  CHECK (fecha_expiracion <= fecha_creacion + interval '15 minutes')
);

CREATE TABLE version_terminos (
  version_terminos  varchar(20) PRIMARY KEY,
  texto             text NOT NULL,
  fecha_publicacion timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE aceptacion_terminos (
  usuario_id       uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  version_terminos varchar(20) NOT NULL REFERENCES version_terminos,
  fecha_aceptacion timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (usuario_id, version_terminos)
);


-- ---------------------------------------------------------------------
-- 4. Configuración y límite diario (con cambios pendientes)
-- ---------------------------------------------------------------------

CREATE TABLE configuracion (
  usuario_id          uuid PRIMARY KEY REFERENCES usuario ON DELETE CASCADE,
  nivel_intervencion  varchar(20) NOT NULL DEFAULT 'SUAVE',
  zona_horaria        varchar(64) NOT NULL,
  fecha_actualizacion timestamptz NOT NULL DEFAULT now(),
  version_registro    integer     NOT NULL DEFAULT 1,
  CHECK (nivel_intervencion IN ('SUAVE', 'INSISTENCIA', 'LIMITACION'))
);

CREATE TABLE configuracion_pendiente (
  usuario_id        uuid PRIMARY KEY REFERENCES configuracion ON DELETE CASCADE,
  zona_horaria      varchar(64) NOT NULL,
  vigente_desde     timestamptz NOT NULL
);

-- Revisión global y creciente que cambia con cada modificación efectiva.
CREATE TABLE version_configuracion_usuario (
  usuario_id            uuid PRIMARY KEY REFERENCES usuario ON DELETE CASCADE,
  version_configuracion integer NOT NULL DEFAULT 1 CHECK (version_configuracion > 0)
);

CREATE TABLE limite_diario (
  usuario_id              uuid PRIMARY KEY REFERENCES usuario ON DELETE CASCADE,
  minutos_base            smallint NOT NULL CHECK (minutos_base BETWEEN 1 AND 1440),
  hora_reinicio           time     NOT NULL DEFAULT '00:00',
  extensiones_habilitadas boolean  NOT NULL DEFAULT true,
  max_extensiones_diarias smallint NOT NULL DEFAULT 0 CHECK (max_extensiones_diarias >= 0),
  fecha_actualizacion     timestamptz NOT NULL DEFAULT now(),
  version_registro        integer     NOT NULL DEFAULT 1
);

CREATE TABLE limite_diario_app (
  usuario_id  uuid NOT NULL REFERENCES limite_diario ON DELETE CASCADE,
  paquete_app varchar(255) NOT NULL,
  PRIMARY KEY (usuario_id, paquete_app)
);

CREATE TABLE limite_diario_pendiente (
  usuario_id              uuid PRIMARY KEY REFERENCES limite_diario ON DELETE CASCADE,
  minutos_base            smallint NOT NULL CHECK (minutos_base BETWEEN 1 AND 1440),
  hora_reinicio           time     NOT NULL,
  extensiones_habilitadas boolean  NOT NULL,
  max_extensiones_diarias smallint NOT NULL CHECK (max_extensiones_diarias >= 0),
  vigente_desde           timestamptz NOT NULL
);

CREATE TABLE limite_diario_pendiente_app (
  usuario_id  uuid NOT NULL REFERENCES limite_diario_pendiente ON DELETE CASCADE,
  paquete_app varchar(255) NOT NULL,
  PRIMARY KEY (usuario_id, paquete_app)
);


-- ---------------------------------------------------------------------
-- 5. Contextos (se borran de verdad: OTR-04 exige borrar su ubicación)
-- ---------------------------------------------------------------------

CREATE TABLE contexto (
  contexto_id           uuid PRIMARY KEY,
  usuario_id            uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  nombre                varchar(60) NOT NULL CHECK (btrim(nombre) <> ''),
  icono                 varchar(40) NOT NULL CHECK (btrim(icono) <> ''),
  activacion_automatica boolean NOT NULL DEFAULT false,
  fecha_actualizacion   timestamptz NOT NULL DEFAULT now(),
  version_registro      integer     NOT NULL DEFAULT 1,
  -- Permite que otras tablas verifiquen que el contexto es del mismo usuario.
  UNIQUE (contexto_id, usuario_id)
);

CREATE TABLE ubicacion (
  contexto_id  uuid PRIMARY KEY REFERENCES contexto ON DELETE CASCADE,
  latitud      numeric(9,6) NOT NULL CHECK (latitud  BETWEEN -90  AND 90),
  longitud     numeric(9,6) NOT NULL CHECK (longitud BETWEEN -180 AND 180),
  radio_metros integer      NOT NULL CHECK (radio_metros > 0)
);

CREATE TABLE contexto_tipo_actividad (
  contexto_id    uuid NOT NULL REFERENCES contexto ON DELETE CASCADE,
  tipo_actividad varchar(30) NOT NULL REFERENCES tipo_actividad,
  PRIMARY KEY (contexto_id, tipo_actividad)
);

-- Un contexto con activación automática debe tener ubicación (se valida al confirmar).
CREATE FUNCTION exigir_ubicacion_si_automatico() RETURNS trigger AS $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM contexto c
    WHERE c.contexto_id = COALESCE(NEW.contexto_id, OLD.contexto_id)
      AND c.activacion_automatica
      AND NOT EXISTS (SELECT 1 FROM ubicacion u WHERE u.contexto_id = c.contexto_id)
  ) THEN
    RAISE EXCEPTION 'El contexto con activación automática requiere ubicación';
  END IF;
  RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER contexto_automatico_con_ubicacion
  AFTER INSERT OR UPDATE ON contexto
  DEFERRABLE INITIALLY DEFERRED
  FOR EACH ROW EXECUTE FUNCTION exigir_ubicacion_si_automatico();

CREATE CONSTRAINT TRIGGER ubicacion_no_se_quita_si_automatico
  AFTER DELETE ON ubicacion
  DEFERRABLE INITIALLY DEFERRED
  FOR EACH ROW EXECUTE FUNCTION exigir_ubicacion_si_automatico();

CREATE TABLE contexto_activo (
  usuario_id        uuid PRIMARY KEY REFERENCES usuario ON DELETE CASCADE,
  contexto_id       uuid,
  origen            varchar(20) NOT NULL CHECK (origen IN ('MANUAL', 'LOCATION')),
  evento_id         uuid NOT NULL,
  fecha_ocurrencia  timestamptz NOT NULL,
  FOREIGN KEY (contexto_id, usuario_id) REFERENCES contexto (contexto_id, usuario_id)
    ON DELETE SET NULL (contexto_id)
);


-- ---------------------------------------------------------------------
-- 6. Reglas (borrado lógico: el historial de intervenciones las referencia)
-- ---------------------------------------------------------------------

CREATE TABLE regla (
  regla_id            uuid PRIMARY KEY,
  usuario_id          uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  tipo_regla          varchar(30) NOT NULL CHECK (tipo_regla IN ('LONG_SESSION', 'FREQUENT_USE')),
  habilitada          boolean NOT NULL DEFAULT true,
  minutos_maximos     smallint,
  minutos_descanso    smallint,
  ventana_horas       smallint,
  fecha_eliminacion   timestamptz,
  fecha_actualizacion timestamptz NOT NULL DEFAULT now(),
  version_registro    integer     NOT NULL DEFAULT 1,
  -- Cada tipo exige sus parámetros y prohíbe los de otro tipo.
  CHECK (
    (tipo_regla = 'LONG_SESSION'
       AND minutos_maximos > 0 AND minutos_descanso > 0 AND ventana_horas IS NULL)
    OR
    (tipo_regla = 'FREQUENT_USE'
       AND minutos_maximos > 0 AND ventana_horas > 0 AND minutos_descanso IS NULL)
  )
);

CREATE TABLE regla_app (
  regla_id    uuid NOT NULL REFERENCES regla ON DELETE CASCADE,
  paquete_app varchar(255) NOT NULL,
  PRIMARY KEY (regla_id, paquete_app)
);


-- ---------------------------------------------------------------------
-- 7. Uso, cobertura e intervenciones
-- ---------------------------------------------------------------------

CREATE TABLE evento_uso (
  evento_uso_id         uuid PRIMARY KEY,
  usuario_id            uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  paquete_app           varchar(255) NOT NULL,
  inicio_sesion         timestamptz NOT NULL,
  fin_sesion            timestamptz NOT NULL,
  fecha_ocurrencia      timestamptz NOT NULL,
  segundos_uso          integer  NOT NULL CHECK (segundos_uso >= 0),
  aperturas             smallint NOT NULL CHECK (aperturas >= 0),
  version_configuracion integer  NOT NULL,
  fecha_recepcion       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (evento_uso_id, usuario_id),
  CHECK (inicio_sesion <= fin_sesion AND fin_sesion <= fecha_ocurrencia),
  CHECK (segundos_uso <= EXTRACT(EPOCH FROM (fin_sesion - inicio_sesion)))
);

CREATE TABLE evento_cobertura (
  evento_cobertura_id   uuid PRIMARY KEY,
  usuario_id            uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  paquete_app           varchar(255) NOT NULL,
  inicio_intervalo      timestamptz NOT NULL,
  fin_intervalo         timestamptz NOT NULL,
  estado_monitoreo      varchar(20) NOT NULL CHECK (estado_monitoreo IN ('AVAILABLE', 'UNAVAILABLE')),
  motivo                text,
  version_configuracion integer NOT NULL,
  fecha_ocurrencia      timestamptz NOT NULL,
  fecha_recepcion       timestamptz NOT NULL DEFAULT now(),
  CHECK (inicio_intervalo < fin_intervalo)
);

CREATE TABLE intervencion (
  intervencion_id    uuid PRIMARY KEY,
  usuario_id         uuid NOT NULL,
  evento_uso_id      uuid NOT NULL UNIQUE,
  por_limite_diario  boolean NOT NULL,
  nivel_solicitado   varchar(20) NOT NULL CHECK (nivel_solicitado IN ('SUAVE', 'INSISTENCIA', 'LIMITACION')),
  nivel_aplicado     varchar(20) NOT NULL CHECK (nivel_aplicado   IN ('SUAVE', 'INSISTENCIA', 'LIMITACION')),
  estado_intervencion varchar(20) NOT NULL DEFAULT 'PENDING',
  aplazamientos      smallint NOT NULL DEFAULT 0 CHECK (aplazamientos BETWEEN 0 AND 2),
  reanudar_en        timestamptz,
  limitada_hasta     timestamptz,
  fecha_creacion     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (intervencion_id, usuario_id),
  FOREIGN KEY (evento_uso_id, usuario_id) REFERENCES evento_uso (evento_uso_id, usuario_id)
    ON DELETE CASCADE,
  CHECK (estado_intervencion IN
    ('PENDING', 'POSTPONED', 'PAUSE_ACCEPTED', 'PRIZE_ACCEPTED', 'APP_LIMITED', 'IGNORED', 'CANCELLED')),
  CHECK (estado_intervencion <> 'POSTPONED'  OR (reanudar_en IS NOT NULL AND aplazamientos >= 1)),
  CHECK (estado_intervencion <> 'APP_LIMITED' OR limitada_hasta IS NOT NULL)
);

-- CASCADE en regla_id: una regla solo se borra físicamente al eliminar al usuario
-- (el borrado normal es lógico).
CREATE TABLE intervencion_regla (
  intervencion_id uuid NOT NULL REFERENCES intervencion ON DELETE CASCADE,
  regla_id        uuid NOT NULL REFERENCES regla ON DELETE CASCADE,
  PRIMARY KEY (intervencion_id, regla_id)
);

CREATE TABLE evento_entrega (
  evento_entrega_id uuid PRIMARY KEY,
  intervencion_id   uuid NOT NULL REFERENCES intervencion ON DELETE CASCADE,
  canal             varchar(20) NOT NULL CHECK (canal IN ('NOTIFICATION', 'OVERLAY', 'ACCESS_LIMITATION')),
  desenlace_entrega varchar(20) NOT NULL CHECK (desenlace_entrega IN ('PRESENTED', 'FAILED', 'UNKNOWN')),
  nivel_solicitado  varchar(20) NOT NULL CHECK (nivel_solicitado IN ('SUAVE', 'INSISTENCIA', 'LIMITACION')),
  nivel_aplicado    varchar(20) NOT NULL CHECK (nivel_aplicado   IN ('SUAVE', 'INSISTENCIA', 'LIMITACION')),
  motivo            text,
  fecha_ocurrencia  timestamptz NOT NULL,
  fecha_recepcion   timestamptz NOT NULL DEFAULT now()
);

-- numero_giro es el "index" de la API; el 3.º giro duplica el premio, no la probabilidad.
CREATE TABLE giro_ruleta (
  giro_ruleta_id    uuid PRIMARY KEY,
  intervencion_id   uuid NOT NULL REFERENCES intervencion ON DELETE CASCADE,
  numero_giro       smallint NOT NULL CHECK (numero_giro BETWEEN 1 AND 3),
  multiplicador     smallint NOT NULL CHECK (multiplicador IN (1, 2)),
  tipo_resultado    varchar(20) NOT NULL CHECK (tipo_resultado IN ('ACTIVITY', 'TIME_PRIZE')),
  tipo_pausa        varchar(30) REFERENCES tipo_pausa,
  minutos_premio    smallint,
  fecha_ocurrencia  timestamptz NOT NULL,
  fecha_validacion  timestamptz NOT NULL,
  aceptado          boolean NOT NULL DEFAULT false,
  descartado        boolean NOT NULL DEFAULT false,
  UNIQUE (intervencion_id, numero_giro),
  CHECK ((numero_giro = 3) = (multiplicador = 2)),
  CHECK (NOT (aceptado AND descartado)),
  CHECK (
    (tipo_resultado = 'ACTIVITY'   AND tipo_pausa IS NOT NULL AND minutos_premio IS NULL)
    OR
    (tipo_resultado = 'TIME_PRIZE' AND tipo_pausa IS NULL     AND minutos_premio = 5 * multiplicador)
  )
);

-- Un resultado aceptado cierra la ruleta de esa intervención.
CREATE UNIQUE INDEX giro_ruleta_un_aceptado_por_intervencion
  ON giro_ruleta (intervencion_id) WHERE aceptado;


-- ---------------------------------------------------------------------
-- 8. Ejercicios
-- ---------------------------------------------------------------------

CREATE TABLE ejercicio (
  ejercicio_id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre                   varchar(80) NOT NULL,
  categoria                varchar(30) NOT NULL REFERENCES tipo_actividad,
  dificultad               smallint NOT NULL CHECK (dificultad BETWEEN 1 AND 5),
  requiere_camara          boolean  NOT NULL DEFAULT false,
  series                   smallint NOT NULL CHECK (series > 0),
  repeticiones             smallint CHECK (repeticiones > 0),
  segundos_activos         smallint CHECK (segundos_activos > 0),
  segundos_por_repeticion  smallint CHECK (segundos_por_repeticion > 0),
  segundos_descanso        smallint NOT NULL DEFAULT 0 CHECK (segundos_descanso >= 0),
  espacio_requerido        varchar(120) NOT NULL,
  referencia_fuente        varchar(255) NOT NULL,
  ejercicio_alternativo_id uuid REFERENCES ejercicio,
  publicado                boolean NOT NULL DEFAULT false,
  -- Se mide por repeticiones o por tiempo, nunca ambos.
  CHECK ((repeticiones IS NOT NULL) <> (segundos_activos IS NOT NULL)),
  CHECK (repeticiones IS NULL OR segundos_por_repeticion IS NOT NULL)
);

CREATE TABLE ejercicio_tipo_pausa (
  ejercicio_id uuid NOT NULL REFERENCES ejercicio ON DELETE CASCADE,
  tipo_pausa   varchar(30) NOT NULL REFERENCES tipo_pausa,
  PRIMARY KEY (ejercicio_id, tipo_pausa)
);

CREATE TABLE ejercicio_paso (
  ejercicio_id uuid NOT NULL REFERENCES ejercicio ON DELETE CASCADE,
  orden        smallint NOT NULL CHECK (orden > 0),
  texto        text NOT NULL,
  PRIMARY KEY (ejercicio_id, orden)
);

CREATE TABLE ejercicio_precaucion (
  ejercicio_id uuid NOT NULL REFERENCES ejercicio ON DELETE CASCADE,
  orden        smallint NOT NULL CHECK (orden > 0),
  texto        text NOT NULL,
  PRIMARY KEY (ejercicio_id, orden)
);

CREATE TABLE ejercicio_senal_detencion (
  ejercicio_id uuid NOT NULL REFERENCES ejercicio ON DELETE CASCADE,
  orden        smallint NOT NULL CHECK (orden > 0),
  texto        text NOT NULL,
  PRIMARY KEY (ejercicio_id, orden)
);

CREATE TABLE ejercicio_revision (
  ejercicio_id    uuid NOT NULL REFERENCES ejercicio ON DELETE CASCADE,
  revisor_nombre  varchar(120) NOT NULL,
  fecha_revision  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (ejercicio_id, revisor_nombre)
);

-- OTR-11: solo se publica con 2 revisores y contenido de seguridad completo.
-- Por eso se inserta como borrador y se publica con un UPDATE posterior.
CREATE FUNCTION exigir_seguridad_para_publicar() RETURNS trigger AS $$
BEGIN
  IF NEW.publicado AND (
       (SELECT count(*) FROM ejercicio_revision        WHERE ejercicio_id = NEW.ejercicio_id) < 2
    OR NOT EXISTS (SELECT 1 FROM ejercicio_paso            WHERE ejercicio_id = NEW.ejercicio_id)
    OR NOT EXISTS (SELECT 1 FROM ejercicio_precaucion      WHERE ejercicio_id = NEW.ejercicio_id)
    OR NOT EXISTS (SELECT 1 FROM ejercicio_senal_detencion WHERE ejercicio_id = NEW.ejercicio_id)
  ) THEN
    RAISE EXCEPTION 'Un ejercicio solo se publica con 2 revisores, pasos, precauciones y señales de detención';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER ejercicio_publicacion_segura
  BEFORE INSERT OR UPDATE ON ejercicio
  FOR EACH ROW EXECUTE FUNCTION exigir_seguridad_para_publicar();

CREATE TABLE preferencia_ejercicio (
  usuario_id          uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  ejercicio_id        uuid NOT NULL REFERENCES ejercicio ON DELETE CASCADE,
  series              smallint CHECK (series > 0),
  segundos_activos    smallint CHECK (segundos_activos > 0),
  segundos_descanso   smallint CHECK (segundos_descanso >= 0),
  excluido            boolean NOT NULL DEFAULT false,
  fecha_actualizacion timestamptz NOT NULL DEFAULT now(),
  version_registro    integer     NOT NULL DEFAULT 1,
  PRIMARY KEY (usuario_id, ejercicio_id)
);

-- Contextos en que el usuario permite un ejercicio.
-- La compatibilidad del catálogo se deriva: ejercicio.categoria está en contexto_tipo_actividad.
CREATE TABLE preferencia_ejercicio_contexto (
  usuario_id   uuid NOT NULL,
  ejercicio_id uuid NOT NULL,
  contexto_id  uuid NOT NULL,
  PRIMARY KEY (usuario_id, ejercicio_id, contexto_id),
  FOREIGN KEY (usuario_id, ejercicio_id) REFERENCES preferencia_ejercicio ON DELETE CASCADE,
  FOREIGN KEY (contexto_id, usuario_id)  REFERENCES contexto (contexto_id, usuario_id) ON DELETE CASCADE
);


-- ---------------------------------------------------------------------
-- 9. Pausas, resultados y recompensas
-- ---------------------------------------------------------------------

CREATE TABLE pausa (
  pausa_id                     uuid PRIMARY KEY,
  usuario_id                   uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  ejercicio_id                 uuid NOT NULL REFERENCES ejercicio,
  intervencion_id              uuid,
  giro_ruleta_id               uuid UNIQUE REFERENCES giro_ruleta ON DELETE SET NULL,
  contexto_id                  uuid,
  origen                       varchar(20) NOT NULL CHECK (origen IN ('INTERVENTION', 'MANUAL')),
  tipo_pausa                   varchar(30) NOT NULL REFERENCES tipo_pausa,
  metodo_verificacion          varchar(20) NOT NULL CHECK (metodo_verificacion IN ('MANUAL', 'MEDIAPIPE')),
  estado_pausa                 varchar(20) NOT NULL DEFAULT 'STARTED'
                                 CHECK (estado_pausa IN ('STARTED', 'COMPLETED', 'ABANDONED', 'CANCELLED')),
  fecha_inicio                 timestamptz NOT NULL,
  -- Configuración efectiva congelada al iniciar (no cambia si se editan preferencias).
  series_efectivas             smallint NOT NULL CHECK (series_efectivas > 0),
  repeticiones_efectivas       smallint CHECK (repeticiones_efectivas > 0),
  segundos_activos_efectivos   smallint CHECK (segundos_activos_efectivos > 0),
  segundos_descanso_efectivos  smallint NOT NULL CHECK (segundos_descanso_efectivos >= 0),
  duracion_estimada_segundos   integer  NOT NULL CHECK (duracion_estimada_segundos > 0),
  UNIQUE (pausa_id, usuario_id),
  FOREIGN KEY (intervencion_id, usuario_id) REFERENCES intervencion (intervencion_id, usuario_id)
    ON DELETE SET NULL (intervencion_id),
  FOREIGN KEY (contexto_id, usuario_id) REFERENCES contexto (contexto_id, usuario_id)
    ON DELETE SET NULL (contexto_id),
  CHECK ((repeticiones_efectivas IS NOT NULL) <> (segundos_activos_efectivos IS NOT NULL)),
  CHECK (origen <> 'MANUAL' OR intervencion_id IS NULL)
);

-- Solo resultados derivados: nunca video, fotos ni landmarks (RNF-01).
CREATE TABLE resultado_pausa (
  resultado_pausa_id    uuid PRIMARY KEY,
  pausa_id              uuid NOT NULL REFERENCES pausa ON DELETE CASCADE,
  metodo                varchar(20) NOT NULL CHECK (metodo IN ('MANUAL', 'MEDIAPIPE')),
  desenlace_pausa       varchar(20) NOT NULL
                          CHECK (desenlace_pausa IN
                            ('COMPLETED', 'ABANDONED', 'CANCELLED', 'NO_DETECTION', 'TECHNICAL_ERROR')),
  repeticiones_contadas smallint NOT NULL CHECK (repeticiones_contadas >= 0),
  series_completadas    smallint NOT NULL CHECK (series_completadas >= 0),
  segundos_activos      smallint NOT NULL CHECK (segundos_activos >= 0),
  actividad_cumplida    boolean  NOT NULL,
  fecha_ocurrencia      timestamptz NOT NULL,
  fecha_recepcion       timestamptz NOT NULL DEFAULT now(),
  CHECK (desenlace_pausa <> 'COMPLETED' OR actividad_cumplida),
  CHECK (desenlace_pausa NOT IN ('NO_DETECTION', 'TECHNICAL_ERROR') OR NOT actividad_cumplida)
);

-- Un solo registro por pausa o giro: evita conceder dos veces el mismo hecho (RNF-08).
CREATE TABLE recompensa (
  recompensa_id       uuid PRIMARY KEY,
  usuario_id          uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  operacion_id        uuid NOT NULL,
  pausa_id            uuid UNIQUE REFERENCES pausa ON DELETE CASCADE,
  giro_ruleta_id      uuid UNIQUE REFERENCES giro_ruleta ON DELETE CASCADE,
  origen_recompensa   varchar(20) GENERATED ALWAYS AS
                        (CASE WHEN pausa_id IS NOT NULL THEN 'PAUSA_ACTIVA' ELSE 'RULETA' END) STORED,
  dia_logico          date NOT NULL,
  minutos             smallint NOT NULL CHECK (minutos IN (5, 10)),
  fecha_otorgamiento  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (usuario_id, operacion_id),
  CHECK (num_nonnulls(pausa_id, giro_ruleta_id) = 1)
);

-- Respuesta guardada de operaciones reintentadas (POST con operation_id).
CREATE TABLE operacion_idempotente (
  usuario_id      uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  operacion_id    uuid NOT NULL,
  tipo_operacion  varchar(30) NOT NULL,
  recurso_id      uuid NOT NULL,
  fecha_creacion  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (usuario_id, operacion_id)
);


-- ---------------------------------------------------------------------
-- 10. Gamificación
-- ---------------------------------------------------------------------

CREATE TABLE racha_usuario (
  usuario_id                     uuid PRIMARY KEY REFERENCES usuario ON DELETE CASCADE,
  racha_actual                   integer NOT NULL DEFAULT 0 CHECK (racha_actual >= 0),
  mejor_racha                    integer NOT NULL DEFAULT 0,
  perdon_disponible              boolean NOT NULL DEFAULT false,
  dias_cumplidos_desde_perdon    integer NOT NULL DEFAULT 0 CHECK (dias_cumplidos_desde_perdon >= 0),
  fecha_actualizacion            timestamptz NOT NULL DEFAULT now(),
  CHECK (mejor_racha >= racha_actual)
);

CREATE TABLE cumplimiento_diario (
  usuario_id    uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  dia_logico    date NOT NULL,
  cumplido      boolean NOT NULL,
  perdon_usado  boolean NOT NULL DEFAULT false,
  PRIMARY KEY (usuario_id, dia_logico),
  CHECK (NOT (cumplido AND perdon_usado))
);

CREATE TABLE definicion_desafio (
  codigo_desafio varchar(40) PRIMARY KEY,
  nombre         varchar(80)  NOT NULL,
  condicion      varchar(255) NOT NULL,
  meta           integer      NOT NULL CHECK (meta > 0)
);

CREATE TABLE desafio_semanal (
  desafio_semanal_id uuid PRIMARY KEY,
  usuario_id         uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  codigo_desafio     varchar(40) NOT NULL REFERENCES definicion_desafio,
  semana_inicio      date NOT NULL CHECK (EXTRACT(ISODOW FROM semana_inicio) = 1),
  avance_actual      integer NOT NULL DEFAULT 0 CHECK (avance_actual >= 0),
  completado         boolean NOT NULL DEFAULT false,
  fecha_completado   timestamptz,
  UNIQUE (usuario_id, semana_inicio),
  CHECK (completado = (fecha_completado IS NOT NULL))
);

-- El id es opaco para que un trofeo secreto no revele su condición.
CREATE TABLE definicion_trofeo (
  trofeo_id  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nombre     varchar(80)  NOT NULL,
  rareza     varchar(20)  NOT NULL CHECK (rareza IN ('COMUN', 'RARO', 'EPICO', 'SECRETO')),
  secreto    boolean      NOT NULL,
  condicion  varchar(255) NOT NULL,
  meta       integer      NOT NULL CHECK (meta > 0),
  CHECK (secreto = (rareza = 'SECRETO'))
);

CREATE TABLE trofeo_usuario (
  usuario_id        uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  trofeo_id         uuid NOT NULL REFERENCES definicion_trofeo,
  avance_actual     integer NOT NULL DEFAULT 0 CHECK (avance_actual >= 0),
  fecha_desbloqueo  timestamptz,
  PRIMARY KEY (usuario_id, trofeo_id)
);


-- ---------------------------------------------------------------------
-- 11. Privacidad
-- ---------------------------------------------------------------------

CREATE TABLE finalidad (
  codigo_finalidad varchar(40) PRIMARY KEY,
  opcional         boolean NOT NULL
);

-- Cada versión del texto se conserva: el consentimiento apunta a la versión aceptada.
CREATE TABLE finalidad_version (
  codigo_finalidad     varchar(40) NOT NULL REFERENCES finalidad,
  version_texto        varchar(20) NOT NULL,
  texto                text NOT NULL,
  duracion             varchar(40) NOT NULL,
  divulgacion_terceros text,
  fecha_publicacion    timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (codigo_finalidad, version_texto)
);

CREATE TABLE finalidad_version_tipo_dato (
  codigo_finalidad varchar(40) NOT NULL,
  version_texto    varchar(20) NOT NULL,
  tipo_dato        varchar(60) NOT NULL,
  PRIMARY KEY (codigo_finalidad, version_texto, tipo_dato),
  FOREIGN KEY (codigo_finalidad, version_texto) REFERENCES finalidad_version ON DELETE CASCADE
);

-- Registro histórico: el estado vigente es el último evento por finalidad.
CREATE TABLE consentimiento (
  consentimiento_id        uuid PRIMARY KEY,
  usuario_id               uuid NOT NULL REFERENCES usuario ON DELETE CASCADE,
  codigo_finalidad         varchar(40) NOT NULL,
  version_texto            varchar(20) NOT NULL,
  estado_consentimiento    varchar(20) NOT NULL CHECK (estado_consentimiento IN ('GRANTED', 'REVOKED')),
  fecha_evento             timestamptz NOT NULL,
  FOREIGN KEY (codigo_finalidad, version_texto) REFERENCES finalidad_version
);

CREATE VIEW consentimiento_vigente AS
SELECT DISTINCT ON (usuario_id, codigo_finalidad)
       usuario_id, codigo_finalidad, version_texto, estado_consentimiento, fecha_evento
FROM consentimiento
ORDER BY usuario_id, codigo_finalidad, fecha_evento DESC;

-- usuario_id queda en NULL al borrar la cuenta: se conserva la constancia de la supresión.
CREATE TABLE solicitud_privacidad (
  solicitud_privacidad_id   uuid PRIMARY KEY,
  usuario_id                uuid REFERENCES usuario ON DELETE SET NULL,
  tipo_solicitud            varchar(20) NOT NULL
                              CHECK (tipo_solicitud IN
                                ('ACCESS', 'RECTIFICATION', 'ERASURE', 'OBJECTION', 'PORTABILITY')),
  estado_solicitud          varchar(30) NOT NULL DEFAULT 'RECEIVED'
                              CHECK (estado_solicitud IN
                                ('RECEIVED', 'PROCESSING', 'COMPLETED', 'NEEDS_INFORMATION')),
  detalles                  text,
  correo_nuevo              varchar(254),
  nombre_nuevo              varchar(100),
  url_descarga              text,
  fecha_expiracion_descarga timestamptz,
  fecha_solicitud           timestamptz NOT NULL DEFAULT now(),
  fecha_completado          timestamptz,
  CHECK (estado_solicitud <> 'COMPLETED' OR fecha_completado IS NOT NULL)
);


-- ---------------------------------------------------------------------
-- 12. Triggers de versión y fecha
-- ---------------------------------------------------------------------

CREATE TRIGGER usuario_tocar               BEFORE UPDATE ON usuario
  FOR EACH ROW EXECUTE FUNCTION tocar_registro();
CREATE TRIGGER configuracion_tocar         BEFORE UPDATE ON configuracion
  FOR EACH ROW EXECUTE FUNCTION tocar_registro();
CREATE TRIGGER limite_diario_tocar         BEFORE UPDATE ON limite_diario
  FOR EACH ROW EXECUTE FUNCTION tocar_registro();
CREATE TRIGGER contexto_tocar              BEFORE UPDATE ON contexto
  FOR EACH ROW EXECUTE FUNCTION tocar_registro();
CREATE TRIGGER regla_tocar                 BEFORE UPDATE ON regla
  FOR EACH ROW EXECUTE FUNCTION tocar_registro();
CREATE TRIGGER preferencia_ejercicio_tocar BEFORE UPDATE ON preferencia_ejercicio
  FOR EACH ROW EXECUTE FUNCTION tocar_registro();


-- ---------------------------------------------------------------------
-- 13. Índices (PostgreSQL no indexa las FK solas)
-- ---------------------------------------------------------------------

CREATE INDEX sesion_usuario_idx              ON sesion (usuario_id);
CREATE INDEX sesion_familia_idx              ON sesion (familia_sesion_id);
CREATE INDEX token_restablecimiento_usuario_idx ON token_restablecimiento_password (usuario_id);
CREATE INDEX contexto_usuario_idx            ON contexto (usuario_id);
CREATE INDEX regla_usuario_idx               ON regla (usuario_id) WHERE fecha_eliminacion IS NULL;
CREATE INDEX evento_uso_usuario_fecha_idx    ON evento_uso (usuario_id, inicio_sesion);
CREATE INDEX evento_cobertura_usuario_idx    ON evento_cobertura (usuario_id, inicio_intervalo);
CREATE INDEX intervencion_usuario_fecha_idx  ON intervencion (usuario_id, fecha_creacion DESC);
CREATE INDEX intervencion_regla_regla_idx    ON intervencion_regla (regla_id);
CREATE INDEX evento_entrega_intervencion_idx ON evento_entrega (intervencion_id, fecha_ocurrencia);
CREATE INDEX pausa_usuario_fecha_idx         ON pausa (usuario_id, fecha_inicio DESC, pausa_id DESC);
CREATE INDEX pausa_ejercicio_idx             ON pausa (ejercicio_id);
CREATE INDEX resultado_pausa_pausa_idx       ON resultado_pausa (pausa_id, fecha_ocurrencia);
CREATE INDEX recompensa_usuario_dia_idx      ON recompensa (usuario_id, dia_logico);
CREATE INDEX desafio_semanal_codigo_idx      ON desafio_semanal (codigo_desafio);
CREATE INDEX trofeo_usuario_trofeo_idx       ON trofeo_usuario (trofeo_id);
CREATE INDEX consentimiento_usuario_idx      ON consentimiento (usuario_id, codigo_finalidad, fecha_evento DESC);
CREATE INDEX solicitud_privacidad_usuario_idx ON solicitud_privacidad (usuario_id);
