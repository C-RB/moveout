-- SOLO DESARROLLO LOCAL. Los revisores y la fuente son ficticios: nadie ha revisado estos
-- ejercicios (OTR-11). No ejecutar en un servidor ni en una entrega.
BEGIN;

-- Usuario con el que se conecta la app de depuración (mientras no exista el inicio de sesión).
INSERT INTO usuario (usuario_id, email, password_hash)
VALUES ('00000000-0000-4000-8000-0000000000aa', 'desarrollo@moveout.local', 'sin-inicio-de-sesion')
ON CONFLICT DO NOTHING;

INSERT INTO ejercicio (ejercicio_id, nombre, categoria, dificultad, requiere_camara, series, repeticiones,
                       segundos_por_repeticion, segundos_descanso, espacio_requerido, referencia_fuente)
VALUES
  ('00000000-0000-4000-8000-000000000001', 'Brazos arriba', 'ESTIRAMIENTO', 1, true, 2, 5, 4, 15,
   'Espacio para levantar los brazos', 'PRUEBA - sin fuente'),
  ('00000000-0000-4000-8000-000000000002', 'Elevación lateral de brazos', 'ESTIRAMIENTO', 1, true, 2, 5, 4, 15,
   'Espacio para abrir los brazos', 'PRUEBA - sin fuente'),
  ('00000000-0000-4000-8000-000000000003', 'Sentadillas Clásicas', 'EJERCICIO_CORTO', 2, true, 3, 10, 3, 30,
   'Dos metros libres', 'PRUEBA - sin fuente')
ON CONFLICT (ejercicio_id) DO NOTHING;

UPDATE ejercicio SET ejercicio_alternativo_id = '00000000-0000-4000-8000-000000000001'
WHERE ejercicio_id = '00000000-0000-4000-8000-000000000003';

INSERT INTO ejercicio_tipo_pausa (ejercicio_id, tipo_pausa) VALUES
  ('00000000-0000-4000-8000-000000000001', 'ESTIRAMIENTO_RAPIDO'),
  ('00000000-0000-4000-8000-000000000002', 'ESTIRAMIENTO_RAPIDO'),
  ('00000000-0000-4000-8000-000000000003', 'EJERCICIOS_CORTOS')
ON CONFLICT DO NOTHING;

INSERT INTO ejercicio_paso (ejercicio_id, orden, texto) VALUES
  ('00000000-0000-4000-8000-000000000001', 1, 'Ponte de frente a la cámara.'),
  ('00000000-0000-4000-8000-000000000001', 2, 'Sube las dos manos sobre la cabeza.'),
  ('00000000-0000-4000-8000-000000000001', 3, 'Bájalas a los costados.'),
  ('00000000-0000-4000-8000-000000000002', 1, 'Ponte de frente, brazos a los costados.'),
  ('00000000-0000-4000-8000-000000000002', 2, 'Súbelos estirados hasta los hombros.'),
  ('00000000-0000-4000-8000-000000000002', 3, 'Bájalos lentamente.'),
  ('00000000-0000-4000-8000-000000000003', 1, 'Separa los pies a la anchura de tus hombros.'),
  ('00000000-0000-4000-8000-000000000003', 2, 'Flexiona rodillas y cadera.'),
  ('00000000-0000-4000-8000-000000000003', 3, 'Sube empujando con los talones.')
ON CONFLICT DO NOTHING;

INSERT INTO ejercicio_precaucion (ejercicio_id, orden, texto) VALUES
  ('00000000-0000-4000-8000-000000000001', 1, 'Muévete sin brusquedad.'),
  ('00000000-0000-4000-8000-000000000002', 1, 'No subas por sobre los hombros si molesta.'),
  ('00000000-0000-4000-8000-000000000003', 1, 'Mantén la espalda recta y las rodillas sin irse hacia adentro.')
ON CONFLICT DO NOTHING;

INSERT INTO ejercicio_senal_detencion (ejercicio_id, orden, texto)
SELECT ejercicio_id, senal.orden, senal.texto
FROM ejercicio
CROSS JOIN (VALUES (1, 'Dolor'), (2, 'Mareo'), (3, 'Pérdida de equilibrio'), (4, 'Malestar')) AS senal (orden, texto)
WHERE referencia_fuente = 'PRUEBA - sin fuente'
ON CONFLICT DO NOTHING;

INSERT INTO ejercicio_revision (ejercicio_id, revisor_nombre)
SELECT ejercicio_id, revisor
FROM ejercicio
CROSS JOIN (VALUES ('PRUEBA - sin revisar 1'), ('PRUEBA - sin revisar 2')) AS prueba (revisor)
WHERE referencia_fuente = 'PRUEBA - sin fuente'
ON CONFLICT DO NOTHING;

UPDATE ejercicio SET publicado = true WHERE referencia_fuente = 'PRUEBA - sin fuente';

COMMIT;
