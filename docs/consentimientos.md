# Consentimientos y activación de contextos

## Reloj y sincronización

Los campos `Instant` de consentimientos, contextos, pausas y cobertura usan UTC
con sufijo `Z`. La API devuelve `422 VALIDATION_ERROR` si representar el instante
en microsegundos perdería información. Los ceros adicionales son válidos.
Esta validación precede a la comparación de eventos y al cálculo de huellas.

PostgreSQL fija el límite de recepción al inicio de la transacción con `now()`.
Una concesión o selección nueva posterior al límite devuelve `422 VALIDATION_ERROR`.
El cliente puede reintentar al alcanzar ese instante. Una revocación adelantada
se aplica a la recepción y conserva su `occurred_at` original en el historial y
en GET. En empates de fecha efectiva gana la revocación y después el UUID mayor.

## Activación por ubicación

El período comienza con la primera concesión posterior a la última revocación
o con la primera concesión de la cuenta si nunca hubo una revocación.
Las concesiones repetidas no reinician el período. La selección `LOCATION`
exige activación automática habilitada y una fecha estrictamente posterior
al inicio del período. Entre selecciones con la misma hora prevalece la última
aceptada. Una selección válida anterior recibe acuse sin sustituir a la vigente.

Una revocación vigente desactiva la automatización y retira la selección
`LOCATION`. Si la revocación llega después de una reconcesión y el estado
sigue en `GRANTED`, solo se retira la selección `LOCATION` que haya quedado
fuera del período. Se conservan las selecciones manuales y las coordenadas.
Una reconcesión por sí sola no reactiva la automatización.

## Idempotencia y revisión de configuración

En las creaciones nuevas de #16 se guarda una huella SHA-256 de los campos
normalizados.
Un reintento idéntico devuelve `200` con el mismo contexto en su estado vigente,
incluso tras editarlo, revocar o volver a conceder ubicación. No restaura
valores ni incrementa versiones. Si se eliminó el contexto, el UUID sigue
reservado y el reintento idéntico devuelve `409 INVALID_STATE` sin recrearlo.

En #16 y #20, reutilizar un UUID del mismo usuario con contenido incompatible
o para una operación nueva de otro tipo en el registro compartido devuelve
`409 IDEMPOTENCY_CONFLICT`. Cada usuario tiene su propio espacio de UUID.

Para #20 se conserva el UUID, la recepción y una huella SHA-256 del evento,
sin almacenar coordenadas en el acuse. Un reintento idéntico devuelve
`DUPLICATE` con la recepción original incluso tras revocar o eliminar el contexto.

La revisión global aumenta una vez por operación y usuario cuando cambian
los contextos o la selección activa. En las creaciones nuevas y en PATCH, las
coordenadas se normalizan a seis decimales, con empates redondeados en
dirección opuesta a cero. Un PATCH equivalente conserva la versión del
contexto y la revisión global.

## Migración desde 0003

La migración fija su propio instante como límite para el historial. Excluye
permanentemente las concesiones futuras y limita las revocaciones futuras a
ese instante. Las recepciones desconocidas de consentimiento permanecen en
`NULL`. Un reintento idéntico sin recepción conocida devuelve `409 INVALID_STATE`.

La reconciliación desactiva automatizaciones sin concesión y retira selecciones
`LOCATION` inválidas. Conserva coordenadas, actividades y selecciones manuales.
Una selección manual histórica aún futura cede ante una selección válida.

Antes de reconciliar, se guarda una huella marcada como reconstruida cuando
el contexto de #16 sigue en su versión inicial. Para estos registros solo
coinciden las coordenadas iguales a las persistidas antes de migrar. Las
variantes que requieren redondeo reciben `409 IDEMPOTENCY_CONFLICT`.
Si el contexto ya se había modificado o eliminado, se conserva la operación
sin huella y sus reintentos devuelven `409 INVALID_STATE`.

La pérdida de precisión es preexistente en #16 y corresponde a su responsable,
Valentina. PostgreSQL 16 en 0003 almacenó `1.2345674999999998` como
`1.234568`. Solo el reintento con la coordenada persistida devolvió `200`.
La huella reconstruida preserva esa coincidencia histórica y la precisión
original de la solicitud queda irrecuperable.

En 0003, #20 podía compartir UUID con otra operación del mismo usuario.
La migración reserva los UUID libres en `operacion_idempotente` y conserva
los acuses que colisionan en `acuse_contexto_0003`, sin sustituir la operación
previa. Solo la migración escribe esas excepciones. Los reintentos verificables
conservan el acuse aunque una nueva selección reemplace a la anterior.

Solo se recuperan los eventos presentes en `contexto_activo`. Si `contexto_id`
es nulo, pudo haber sido borrado al eliminar el contexto. Se reserva el UUID
y se conserva la recepción sin atribuir una huella. Todo reintento de ese
evento devuelve `409 INVALID_STATE`.

## Dependencias de integración

La instantánea #28 y la participación de los demás módulos en la revisión
global corresponden a sus respectivas integraciones.

## Deudas técnicas abiertas

### Identificación del período en #20

Con un UUID desconocido y una fecha aparentemente válida dentro del período
actual, #20 no permite distinguir una activación offline antigua con el reloj
adelantado de una nueva. Resolverlo requiere acordar un identificador de la
concesión o de su período.

### H07 · Cabeceras HTTP

Las fichas #48 y #49 requieren `Accept: application/json` y #49 también
`Content-Type: application/json`. La API comprueba la autenticación, pero no
exige Accept explícito ni negocia todos sus valores. FastAPI procesa el cuerpo
según el tipo de contenido. Queda por acordar una política común de validación
de cabeceras y errores para toda la API.
