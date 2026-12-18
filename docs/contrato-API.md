# Índice de contratos y encargados

| ID | Método | Endpoint | Encargado |
| :---- | :---- | :---- | :---- |
| #01 | **POST** | /auth/register | Belén |
| #02 | **POST** | /auth/login | Belén |
| #03 | **POST** | /auth/refresh | Belén |
| #04 | **POST** | /auth/logout | Belén |
| #05 | **POST** | /auth/password/forgot | Belén |
| #06 | **POST** | /auth/password/reset | Belén |
| #07 | **GET** | /me | Belén |
| #08 | **PATCH** | /me | Belén |
| #09 | **GET** | /me/settings | Belén |
| #10 | **PATCH** | /me/settings | Belén |
| #11 | **GET** | /me/daily-limit | Viviana |
| #12 | **PUT** | /me/daily-limit | Viviana |
| #13 | **GET** | /me/rules-state | Viviana |
| #14 | **GET** | /me/daily-limit/suggestion | Viviana |
| #15 | **GET** | /contexts | Valentina |
| #16 | **POST** | /contexts | Valentina |
| #17 | **PATCH** | /contexts/{id} | Valentina |
| #18 | **DELETE** | /contexts/{id} | Valentina |
| #19 | **GET** | /me/active-context | Valentina |
| #20 | **POST** | /me/active-context/events | Valentina |
| #21 | **GET** | /rules | Viviana |
| #22 | **POST** | /rules | Viviana |
| #23 | **PATCH** | /rules/{id} | Viviana |
| #24 | **DELETE** | /rules/{id} | Viviana |
| #25 | **POST** | /usage-events/batch | Andrés |
| #26 | **GET** | /usage-events | Andrés |
| #27 | **GET** | /usage/weekly-averages | Andrés |
| #28 | **GET** | /me/sync-state | Camilo, Andrés, Viviana y Valentina |
| #29 | **GET** | /interventions | Andrés |
| #30 | **GET** | /interventions/{id} | Andrés |
| #31 | **POST** | /interventions/{id}/events | Andrés |
| #32 | **GET** | /exercises | Camilo |
| #33 | **GET** | /exercises/{id} | Camilo |
| #34 | **GET** | /me/exercise-preferences/{id} | Camilo |
| #35 | **PUT** | /me/exercise-preferences/{id} | Camilo |
| #36 | **POST** | /pauses | Camilo |
| #37 | **GET** | /pauses/{id} | Camilo |
| #38 | **POST** | /pauses/{id}/results | Camilo |
| #39 | **POST** | /interventions/{id}/roulette/spins | Viviana |
| #40 | **POST** | /roulette/spins/{id}/accept | Viviana |
| #41 | **GET** | /metrics | Valentina |
| #42 | **GET** | /metrics/weekly-summary | Valentina |
| #43 | **GET** | /metrics/pilot-indicators | Valentina |
| #44 | **GET** | /gamification/progress | Andrés |
| #45 | **GET** | /gamification/challenges | Andrés |
| #46 | **GET** | /gamification/trophies | Camilo |
| #47 | **GET** | /privacy/notices | Valentina |
| #48 | **GET** | /me/consents | Andrés |
| #49 | **POST** | /me/consents/events | Andrés |
| #50 | **POST** | /me/privacy-requests | Valentina |
| #51 | **GET** | /me/privacy-requests/{id} | Valentina |
| #52 | **GET** | /health | Camilo, Andrés, Viviana y Valentina |
| #53 | **POST** | /usage-coverage/events | Camilo |
| #54 | **POST** | /interventions/{id}/delivery-events | Camilo |
| #55 | **GET** | /pauses | Camilo |

**Estado de implementación backend de Belén:** los contratos #01–#10 están implementados. El OpenAPI de endpoints de Belén refleja las rutas presentes en el código.

## Contrato #01 — Implementado en backend

**Responsable: Belén | POST /auth/register**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /auth/register |
| **Versión de API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Crea la cuenta de un usuario adulto y devuelve sus credenciales de autenticación. |
| **URL completa** | https://[dominio]/api/v1/auth/register |
| **Parámetros de entrada** | No tiene parámetros de ruta ni de consulta. |
| **Cabeceras requeridas** | Content-Type: application/json; Accept: application/json |
| **Cuerpo de solicitud** | `{email, password, password_confirmation, terms_accepted:true, terms_version, adult_confirmed:true, name?}`. `name` puede omitirse o ser `null`; si se envía como texto no debe superar 100 caracteres, se recortan espacios y no puede quedar vacío. No se permiten propiedades adicionales. |
| **Autenticación** | No requiere access token; registro público controlado. |
| **Respuesta / esquema** | 201 {data:{user:Account, tokens:TokenPair}}. Registro exitoso; respuesta pública sin access token previo. |
| **Reglas y validaciones** | Correo válido de hasta 254 caracteres; el backend recorta espacios y convierte a minúsculas. La contraseña y su confirmación se normalizan a NFC antes de compararse y deben tener entre 15 y 128 puntos de código Unicode; no se exigen reglas de composición. `terms_accepted` y `adult_confirmed` deben ser literalmente `true`; su ausencia o falsedad produce `422 VALIDATION_ERROR` (el código no emite `AGE_REQUIREMENT`). `terms_version` debe coincidir con `CURRENT_TERMS_VERSION` y esa versión debe existir en `version_terminos`: configuración vacía o discrepante produce `422 VALIDATION_ERROR`; una versión configurada sin fila publicada produce `500 TERMS_VERSION_UNAVAILABLE`. El nombre es opcional. Campos extra se rechazan. Cuenta, configuración inicial, revisión global, aceptación de términos y sesión se crean en una transacción. La contraseña se guarda con Argon2id; la sesión guarda el hash del refresh token. Se devuelve un JWT de acceso con vigencia máxima de 15 minutos y un refresh opaco con vigencia máxima de 30 días. Correo duplicado: `409 EMAIL_ALREADY_REGISTERED`. Límite local en memoria por proceso, IP y correo normalizado, predeterminado a 5 solicitudes por 15 minutos; al excederlo responde `429 RATE_LIMITED` con `Retry-After`. En producción también se debe limitar en el proxy o borde. |
| **Trazabilidad SRS** | RF-01, RNF-05, RNF-06, RNF-07, OTR-05, OTR-06 y OTR-07. `adult_confirmed` es una autocertificación, no verificación de identidad. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **201** | Cuenta creada; incluye `Cache-Control: no-store`. El refresh token vence como máximo en 30 días. | `{"data":{"user":{"id":"11111111-1111-4111-8111-111111111111","email":"usuario@ejemplo.cl","name":null,"created_at":"2026-12-14T15:00:00Z"},"tokens":{"access_token":"TOKEN_EJEMPLO","token_type":"Bearer","expires_in":900,"refresh_token":"REFRESH_EJEMPLO","refresh_expires_at":"2027-01-13T15:00:00Z"}}}` |
| **409** | Correo duplicado | `{"error":{"code":"EMAIL_ALREADY_REGISTERED","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Cuerpo inválido, confirmación de contraseña inválida o versión de términos no vigente | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[{"field":"terms_version","issue":"invalid_terms_version"}],"request_id":"req_ejemplo"}}` |
| **429** | Límite de solicitudes excedido; incluye `Retry-After` en segundos | `{"error":{"code":"RATE_LIMITED","message":"Demasiadas solicitudes","details":[],"request_id":"req_ejemplo"}}` |
| **500** | La versión configurada no está publicada (`TERMS_VERSION_UNAVAILABLE`) o ocurrió un error interno (`INTERNAL_ERROR`) | `{"error":{"code":"TERMS_VERSION_UNAVAILABLE","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #02 — Implementado en backend

**Responsable: Belén  |  POST /auth/login**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /auth/login |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Inicia sesión y emite credenciales. |
| **URL completa** | https://[dominio]/api/v1/auth/login |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json |
| **Cuerpo de solicitud** | `{email, password}`. No se permiten propiedades adicionales. |
| **Autenticación** | No requiere Bearer; validaciones de acceso público. |
| **Respuesta / esquema** | 200 {data:{user:Account, tokens:TokenPair}}. |
| **Reglas y validaciones** | Correo válido de hasta 254 caracteres, recortado y convertido a minúsculas. Contraseña entre 1 y 128 caracteres después de normalizar a NFC. Credenciales incorrectas devuelven siempre `401 INVALID_CREDENTIALS`, tanto para una cuenta inexistente como para una contraseña equivocada. Al autenticar correctamente, el servidor emite un JWT de acceso con vigencia máxima de 15 minutos y un refresh opaco con vigencia máxima de 30 días; el refresh se guarda como hash. Límite local en memoria por proceso, IP y correo normalizado, predeterminado a 10 solicitudes por 15 minutos; al excederlo responde `429 RATE_LIMITED` con `Retry-After`. En producción también se debe limitar en el proxy o borde. |
| **Trazabilidad SRS** | RF-01, RNF-05, RNF-06, RNF-07, OTR-05, OTR-06 y OTR-07. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Sesión iniciada; incluye `Cache-Control: no-store`. | `{"data":{"user":{"id":"11111111-1111-4111-8111-111111111111","email":"usuario@ejemplo.cl","name":"Usuario ejemplo","created_at":"2026-12-14T15:00:00Z"},"tokens":{"access_token":"TOKEN_EJEMPLO","token_type":"Bearer","expires_in":900,"refresh_token":"REFRESH_EJEMPLO","refresh_expires_at":"2027-01-13T15:00:00Z"}}}` |
| **401** | Credenciales inválidas; mismo código para correo inexistente y contraseña incorrecta | `{"error":{"code":"INVALID_CREDENTIALS","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Cuerpo inválido | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **429** | Límite de solicitudes excedido; incluye `Retry-After` en segundos | `{"error":{"code":"RATE_LIMITED","message":"Demasiadas solicitudes","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Error interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #03 — Implementado en backend

**Responsable: Belén  |  POST /auth/refresh**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /auth/refresh |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Consume el refresh token actual, crea una sesión sucesora en la misma familia y devuelve un nuevo par de tokens. |
| **URL completa** | https://[dominio]/api/v1/auth/refresh |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json |
| **Cuerpo de solicitud** | {refresh_token:string}. Sin Bearer requerido. |
| **Autenticación** | Refresh token enviado en cuerpo de solicitud. |
| **Respuesta / esquema** | 200 `{data:TokenPair}`. Incluye `Cache-Control: no-store`. |
| **Reglas y validaciones** | El refresh token opaco (32–512 caracteres en el cuerpo; 256 bits generado por el servidor) es de un solo uso. La renovación valida expiración/revocación y bloquea la sesión durante la rotación. Una renovación válida revoca el registro anterior y crea uno sucesor con el mismo usuario y familia. Token desconocido, vencido o revocado: `401 INVALID_REFRESH_TOKEN`. Reutilizar un token rotado revoca toda la familia y exige iniciar sesión otra vez. Límite local en memoria por proceso e IP/token, predeterminado a 20 solicitudes por 15 minutos; `429 RATE_LIMITED` incluye `Retry-After`. |
| **Trazabilidad SRS** | RF-01, RNF-05, RNF-06, RNF-07, OTR-05, OTR-06 y OTR-07. El access token vence en un máximo de 15 minutos y el refresh en un máximo de 30 días. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Par nuevo de tokens | `{"data":{"access_token":"TOKEN_ACCESO_NUEVO","token_type":"Bearer","expires_in":900,"refresh_token":"REFRESH_NUEVO","refresh_expires_at":"2027-01-13T15:00:00Z"}}` |
| **401** | Refresh token inválido, vencido, revocado o reutilizado | `{"error":{"code":"INVALID_REFRESH_TOKEN","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **429** | Límite de solicitudes excedido; incluye `Retry-After` | `{"error":{"code":"RATE_LIMITED","message":"Demasiadas solicitudes","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #04 — Implementado en backend

**Responsable: Belén  |  POST /auth/logout**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /auth/logout |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Cierra y revoca la sesión. |
| **URL completa** | https://[dominio]/api/v1/auth/logout |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json |
| **Cuerpo de solicitud** | {refresh_token:string}. |
| **Autenticación** | Refresh token enviado en cuerpo de solicitud. |
| **Respuesta / esquema** | 204 sin cuerpo. |
| **Reglas y validaciones** | Un refresh token reconocido revoca todas las sesiones de su familia; repetir la solicitud con el token ya revocado responde `204`. Un token desconocido responde `401 INVALID_REFRESH_TOKEN`. El cierre es público y recibe el token en el cuerpo. Límite local en memoria por proceso e IP/token, predeterminado a 20 solicitudes por 15 minutos; `429 RATE_LIMITED` incluye `Retry-After`. Las rutas protegidas comprueban en base de datos que el `sid` del JWT siga vigente y no esté revocado. |
| **Trazabilidad SRS** | RF-01, RNF-05, RNF-06, RNF-07, OTR-05, OTR-06 y OTR-07. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **204** | Operación completada sin cuerpo | `(sin cuerpo)` |
| **401** | Token de renovación desconocido | `{"error":{"code":"INVALID_REFRESH_TOKEN","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **429** | Límite de solicitudes excedido; incluye `Retry-After` | `{"error":{"code":"RATE_LIMITED","message":"Demasiadas solicitudes","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #05 — Implementado en backend

**Responsable: Belén  |  POST /auth/password/forgot**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /auth/password/forgot |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Solicita restablecimiento sin revelar cuentas existentes. |
| **URL completa** | https://[dominio]/api/v1/auth/password/forgot |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json |
| **Cuerpo de solicitud** | {email:string}. |
| **Autenticación** | No requiere Bearer; validaciones de acceso público. |
| **Respuesta / esquema** | 202 {data:{status:"REQUEST_ACCEPTED"}}. |
| **Reglas y validaciones** | Con SMTP configurado, responder siempre `202 REQUEST_ACCEPTED`, exista o no la cuenta; la respuesta no revela identidades ni incluye el token. Para una cuenta existente, invalida solicitudes anteriores, guarda solo el hash SHA-256 de un token aleatorio de 256 bits con vigencia máxima de 15 minutos y agenda su envío mediante SMTP en segundo plano. Un fallo de entrega se registra sin incluir correo ni token; la respuesta HTTP permanece genérica. SMTP ausente o incompleto produce `503 EMAIL_DELIVERY_UNAVAILABLE` antes de consultar la cuenta, igual para correos existentes o inexistentes. Límite local en memoria por proceso e IP/correo, predeterminado a 3 solicitudes por 15 minutos; `429 RATE_LIMITED` incluye `Retry-After`. |
| **Trazabilidad SRS** | RF-01, RNF-05, RNF-06, RNF-07, OTR-05, OTR-06 y OTR-07. El despliegue debe configurar un servidor SMTP seguro para habilitar esta operación. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **202** | Respuesta exitosa conforme al esquema | `{"data":{"status":"REQUEST_ACCEPTED"}}` |
| **429** | Exceso de solicitudes; incluye `Retry-After` | `{"error":{"code":"RATE_LIMITED","message":"Demasiadas solicitudes","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **503** | SMTP no configurado | `{"error":{"code":"EMAIL_DELIVERY_UNAVAILABLE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #06 — Implementado en backend

**Responsable: Belén  |  POST /auth/password/reset**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /auth/password/reset |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Cambia contraseña con token de uso único. |
| **URL completa** | https://[dominio]/api/v1/auth/password/reset |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json |
| **Cuerpo de solicitud** | {reset_token:string, password:string, password_confirmation:string}. |
| **Autenticación** | No requiere Bearer; validaciones de acceso público. |
| **Respuesta / esquema** | 204 sin cuerpo. |
| **Reglas y validaciones** | `reset_token` es obligatorio (32–512 caracteres), de un solo uso y vence como máximo a los 15 minutos. La nueva contraseña y confirmación deben coincidir luego de normalizar a NFC y cumplir entre 15 y 128 puntos de código Unicode. Token desconocido, vencido o ya consumido: `422 INVALID_RESET_TOKEN`; cuerpo o contraseña inválidos: `422 VALIDATION_ERROR`. El consumo, actualización del hash Argon2id, invalidación de otros tokens de restablecimiento y revocación de todas las sesiones del usuario ocurren en una única transacción. Límite local en memoria por proceso e IP/token, predeterminado a 5 solicitudes por 15 minutos; `429 RATE_LIMITED` incluye `Retry-After`. |
| **Trazabilidad SRS** | RF-01, RNF-05, RNF-06, RNF-07, OTR-05, OTR-06 y OTR-07. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **204** | Operación completada sin cuerpo | `(sin cuerpo)` |
| **422** | Token inválido, vencido o consumido | `{"error":{"code":"INVALID_RESET_TOKEN","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **429** | Límite de solicitudes excedido; incluye `Retry-After` | `{"error":{"code":"RATE_LIMITED","message":"Demasiadas solicitudes","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #07 — Implementado en backend

**Responsable: Belén  |  GET /me**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta el perfil del usuario autenticado, sin modificarlo. |
| **URL completa** | https://[dominio]/api/v1/me |
| **Parámetros de entrada** | No tiene parámetros de ruta ni consulta; GET sin cuerpo ni cabecera If-Match. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Profile}. Profile incluye Account, version, updated_at, intervention_level:Level y gamification:ProgressSummary; el progreso es informativo y no concede XP. Envía ETag con la versión del usuario y Cache-Control: no-store. |
| **Reglas y validaciones** | Lectura restringida al titular mediante Bearer válido. Sin campos editables, cursor ni filtros. El nivel de intervención se representa mediante Level. La racha y el desafío se leen para el día/semana local vigente; los trofeos cuentan solo los desbloqueados. |
| **Trazabilidad SRS** | Trazabilidad: RF-02, RF-03, RF-07, RF-09, RF-10, RF-37, RF-38 y RNF-15. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"id":"11111111-1111-4111-8111-111111111111","email":"usuario@ejemplo.cl","name":"Usuario ejemplo","created_at":"2026-10-09T15:00:00Z","version":1,"updated_at":"2026-10-09T15:00:00Z","intervention_level":"SUAVE","gamification":{"streak_days":7,"challenge_completed":false,"trophies_unlocked":2}}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #08 — Implementado en backend

**Responsable: Belén  |  PATCH /me**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me |
| **Versión de la API** | v1 |
| **Método HTTP** | PATCH |
| **Descripción** | Actualiza únicamente el nombre editable del perfil autenticado. |
| **URL completa** | https://[dominio]/api/v1/me |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>`; If-Match: "`<version>`" |
| **Cuerpo de solicitud** | {name:string}, con If-Match. El nombre es obligatorio en este PATCH. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Profile}. Profile = Account + {version:integer, updated_at:instant, intervention_level:Level, gamification:ProgressSummary}. ProgressSummary = {streak_days:integer, challenge_completed:boolean, trophies_unlocked:integer}. RF-02/RF-37 solo exigen rachas, desafíos y trofeos; no existe xp_total ni adjudicación de XP. El PATCH no modifica progreso, rachas, desafíos ni trofeos. |
| **Reglas y validaciones** | name de 1 a 100 caracteres tras recortar espacios (D02); se rechaza vacío. If-Match es obligatorio y debe ser la versión entre comillas. La actualización compara versión de forma atómica; un ETag desactualizado responde 412 VERSION_CONFLICT. PATCH no modifica progreso ni correo; rectificación de correo se tramita por privacidad. Level = SUAVE\|INSISTENCIA\|LIMITACION. |
| **Trazabilidad SRS** | Trazabilidad: RF-02, RF-03, RF-07, RF-09, RF-10, RF-37, RF-38 y RNF-15. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"id":"11111111-1111-4111-8111-111111111111","email":"usuario@ejemplo.cl","name":"Usuario ejemplo","created_at":"2026-10-09T15:00:00Z","version":1,"updated_at":"2026-10-09T15:00:00Z","intervention_level":"SUAVE","gamification":{"streak_days":7,"challenge_completed":false,"trophies_unlocked":2}}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **412** | Precondición If-Match no vigente | `{"error":{"code":"VERSION_CONFLICT","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #09 — Implementado en backend

**Responsable: Belén  |  GET /me/settings**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/settings |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta la configuración efectiva de nivel de intervención y zona horaria. |
| **URL completa** | https://[dominio]/api/v1/me/settings |
| **Parámetros de entrada** | No tiene parámetros de ruta ni consulta; GET sin cuerpo ni cabecera If-Match. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:UserSettings}. UserSettings = {intervention_level:Level, time_zone:zone, version:integer, updated_at:instant, pending:{time_zone:zone, effective_from:instant}\|null}. |
| **Reglas y validaciones** | Zona IANA válida. D07: cambios de zona entran en vigor al siguiente reinicio calculado con la zona vigente y `limite_diario.hora_reinicio`; si no existe límite, se usa 00:00. `effective_from` es UTC. El primer acceso a configuración en o después de ese instante aplica el cambio una sola vez, dentro de una transacción. Para una hora DST repetida se elige la primera ocurrencia; una hora inexistente se desplaza por la duración del salto, igual que el día lógico. No se regeneran recompensas al cambiar zona. |
| **Trazabilidad SRS** | Trazabilidad: RF-02, RF-03, RF-07, RF-09, RF-10, RF-37, RF-38 y RNF-15. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"intervention_level":"SUAVE","time_zone":"America/Santiago","version":1,"updated_at":"2026-10-09T15:00:00Z","pending":null}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #10 — Implementado en backend

**Responsable: Belén  |  PATCH /me/settings**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/settings |
| **Versión de la API** | v1 |
| **Método HTTP** | PATCH |
| **Descripción** | Actualiza la configuración de nivel de intervención y/o zona horaria mediante If-Match. |
| **URL completa** | https://[dominio]/api/v1/me/settings |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>`; If-Match: "`<version>`" |
| **Cuerpo de solicitud** | {intervention_level?:Level, time_zone?:zone}, con al menos un campo no nulo e If-Match. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:UserSettings}. UserSettings = {intervention_level:Level, time_zone:zone, version:integer, updated_at:instant, pending:{time_zone:zone, effective_from:instant}\|null}. |
| **Reglas y validaciones** | `If-Match` obligatorio con versión entre comillas. El nivel cambia inmediatamente. Zona IANA válida: se programa al próximo reinicio calculado con la zona vigente y `limite_diario.hora_reinicio`; sin límite, se usa 00:00. Un cambio pendiente puede reemplazarse o cancelarse enviando la zona actualmente efectiva. Su aplicación diferida es transaccional e incrementa la revisión global de configuración; programarlo no la incrementa. `effective_from` es UTC. Resolución DST: primera ocurrencia para una hora repetida y desplazamiento por la duración del salto para una inexistente, igual que el día lógico. No se regeneran recompensas. El ETag por recurso avanza ante cambios efectivos o del cambio pendiente. |
| **Trazabilidad SRS** | Trazabilidad: RF-02, RF-03, RF-07, RF-09, RF-10, RF-37, RF-38 y RNF-15. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"intervention_level":"SUAVE","time_zone":"America/Santiago","version":1,"updated_at":"2026-10-09T15:00:00Z","pending":null}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **412** | Precondición If-Match no vigente | `{"error":{"code":"VERSION_CONFLICT","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #11

**Responsable: Viviana  |  GET /me/daily-limit**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/daily-limit |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta el límite diario efectivo y su configuración pendiente. |
| **URL completa** | https://[dominio]/api/v1/me/daily-limit |
| **Parámetros de entrada** | No tiene parámetros de ruta ni de consulta. Método GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:DailyLimit}. DailyLimit = DailyLimitInput + {version:integer, updated_at:instant, pending:{configuration:DailyLimitInput, effective_from:instant}\|null}. En el objeto raíz se devuelve la configuración efectivamente vigente; pending contiene solo la próxima configuración. |
| **Reglas y validaciones** | apps únicas y no vacías, base_minutes>0, max_daily_extensions>=0. El límite compartido es obligatorio según RF-07/RF-38 y contabiliza conjuntamente pausas calificables y premios de ruleta. D08 define max_daily_extensions como NÚMERO de concesiones, no minutos: un premio de +5 o de +10 consume una unidad. Cambios del grupo, reinicio y máximos se aplican al siguiente día lógico como decisión D07; validar fronteras de RNF-15. |
| **Trazabilidad SRS** | Trazabilidad: RF-02, RF-03, RF-07, RF-09, RF-10, RF-37, RF-38 y RNF-15. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"app_packages":["com.app.ejemplo"],"base_minutes":60,"reset_time":"00:00","active_break_extensions_enabled":true,"max_daily_extensions":2,"version":1,"updated_at":"2026-10-09T15:00:00Z","pending":null}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #12

**Responsable: Viviana |  PUT /me/daily-limit**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/daily-limit |
| **Versión de la API** | v1 |
| **Método HTTP** | PUT |
| **Descripción** | Actualiza la configuración del límite diario mediante If-Match, con vigencia programada. |
| **URL completa** | https://[dominio]/api/v1/me/daily-limit |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>`; If-Match: "`<version>`" |
| **Cuerpo de solicitud** | DailyLimitInput, con If-Match. DailyLimitInput = {app_packages:string[], base_minutes:integer, reset_time:time, active_break_extensions_enabled:boolean, max_daily_extensions:integer}. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:DailyLimit}. DailyLimit = DailyLimitInput + {version:integer, updated_at:instant, pending:{configuration:DailyLimitInput, effective_from:instant}\|null}. En el objeto raíz se devuelve la configuración efectivamente vigente; pending contiene solo la próxima configuración. |
| **Reglas y validaciones** | apps únicas y no vacías, base_minutes>0, max_daily_extensions>=0. El límite compartido es obligatorio según RF-07/RF-38 y contabiliza conjuntamente pausas calificables y premios de ruleta. D08 define max_daily_extensions como NÚMERO de concesiones, no minutos: un premio de +5 o de +10 consume una unidad. Cambios del grupo, reinicio y máximos se aplican al siguiente día lógico como decisión D07; validar fronteras de RNF-15. |
| **Trazabilidad SRS** | Trazabilidad: RF-02, RF-03, RF-07, RF-09, RF-10, RF-37, RF-38 y RNF-15. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"app_packages":["com.app.ejemplo"],"base_minutes":60,"reset_time":"00:00","active_break_extensions_enabled":true,"max_daily_extensions":2,"version":1,"updated_at":"2026-10-09T15:00:00Z","pending":null}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **412** | Precondición If-Match no vigente | `{"error":{"code":"VERSION_CONFLICT","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #13

**Responsable: Viviana  |  GET /me/rules-state**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/rules-state |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Entrega saldo diario, tiempo usado y reglas vigentes. |
| **URL completa** | https://[dominio]/api/v1/me/rules-state |
| **Parámetros de entrada** | No tiene parámetros de ruta ni de consulta. Método GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:RulesState}. RulesState = {day:Day, base_minutes:integer, extra_minutes:integer, effective_minutes:integer, used_seconds:integer, remaining_seconds:integer, extension_count:integer, max_daily_extensions:integer, compliant_days:integer, rules:Rule[]}. |
| **Reglas y validaciones** | effective_minutes = base_minutes + extra_minutes, contando solo recompensas confirmadas por el backend. remaining_seconds = max(0, effective_minutes*60 - used_seconds). extension_count es número de concesiones, sin incluir candidatas pendientes offline; no cuenta minutos ni premios provisionales. Día lógico según RNF-15. |
| **Trazabilidad SRS** | Trazabilidad: RF-02, RF-03, RF-07, RF-09, RF-10, RF-37, RF-38 y RNF-15. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"day":{"logical_day":"2026-10-09","starts_at":"2026-10-09T03:00:00Z","ends_at":"2026-10-10T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"},"base_minutes":60,"extra_minutes":5,"effective_minutes":65,"used_seconds":2400,"remaining_seconds":1500,"extension_count":1,"max_daily_extensions":2,"compliant_days":7,"rules":[{"id":"22222222-2222-4222-8222-222222222222","type":"LONG_SESSION","app_packages":["com.app.ejemplo"],"enabled":true,"max_minutes":30,"rest_minutes":5,"version":1,"updated_at":"2026-10-09T15:00:00Z"}]}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #14

**Responsable: Viviana  |  GET /me/daily-limit/suggestion**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/daily-limit/suggestion |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Calcula límite inicial sugerido según última semana observada. |
| **URL completa** | https://[dominio]/api/v1/me/daily-limit/suggestion |
| **Parámetros de entrada** | Query: ?app_package=`<package>` repetible; lista no vacía. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{suggested_minutes:integer\|null, average_daily_seconds:integer\|null, observed_days:integer, from:instant, to:instant, method:string, reason:string\|null}}. |
| **Reglas y validaciones** | D09 propone media de los últimos siete días lógicos completos, solo días con cobertura de monitoreo conocida; redondeo hacia arriba a minutos. Sin datos: valores null y reason=INSUFFICIENT_DATA. El usuario confirma el límite; no se aplica automáticamente. |
| **Trazabilidad SRS** | Trazabilidad: RF-02, RF-03, RF-07, RF-09, RF-10, RF-37, RF-38 y RNF-15. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"suggested_minutes":60,"average_daily_seconds":3500,"observed_days":7,"from":"2026-10-01T03:00:00Z","to":"2026-10-08T03:00:00Z","method":"MEAN_LAST_7_DAYS","reason":null}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_QUERY","message":"Los parámetros de consulta no son válidos","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #15

**Responsable: Valentina  |  GET /contexts**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /contexts |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Lista contextos configurados del usuario. |
| **URL completa** | https://[dominio]/api/v1/contexts |
| **Parámetros de entrada** | Query opcional: limit?:integer (1..100), cursor?:string. No acepta cuerpo de creación; GET paginado. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Context[], pagination:Pagination}. Solo lista contextos del usuario autenticado. |
| **Reglas y validaciones** | Aplicar filtros y paginación según Pagination; sin modificar ni crear contextos. La activación automática exige consentimiento y permisos conforme a Context, pero se configura en POST/PATCH. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":[{"id":"22222222-2222-4222-8222-222222222222","name":"Casa","icon":"home","location":null,"auto_activation":false,"allowed_activity_types":["ESTIRAMIENTO"],"version":1,"updated_at":"2026-10-09T15:00:00Z"}],"pagination":{"next_cursor":null,"has_more":false}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_CURSOR","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #16

**Responsable: Valentina  |  POST /contexts**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /contexts |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Crea un contexto nuevo del usuario. |
| **URL completa** | https://[dominio]/api/v1/contexts |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | ContextInput + {operation_id:UUID}. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 201 {data:Context}; un reintento con igual operation_id devuelve el recurso original sin duplicarlo. |
| **Reglas y validaciones** | Nombre e icono no vacíos; actividades no vacías y sin duplicados. Coordenadas dentro de [-90,90] y [-180,180], radio>0. auto_activation=true exige location, consentimiento de ubicación y estado de permiso disponible; sin permiso debe elegirse manualmente. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **201** | Recurso creado | `{"data":{"id":"22222222-2222-4222-8222-222222222222","name":"Casa","icon":"home","location":null,"auto_activation":false,"allowed_activity_types":["ESTIRAMIENTO"],"version":1,"updated_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Conflicto de operación | `{"error":{"code":"INVALID_STATE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #17

**Responsable: Valentina  |  PATCH /contexts/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /contexts/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | PATCH |
| **Descripción** | Actualiza parcialmente un contexto propio identificado por UUID. |
| **URL completa** | https://[dominio]/api/v1/contexts/{id} |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>`; If-Match: "`<version>`" |
| **Cuerpo de solicitud** | Objeto parcial no vacío de ContextInput, con If-Match: "`<version>`"; no se admite operación DELETE en el cuerpo. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Context} con la nueva version y updated_at. |
| **Reglas y validaciones** | Validar campos presentes, ubicación, consentimiento y activación automática. El If-Match debe coincidir; 412 VERSION_CONFLICT si la versión difiere. No elimina el contexto ni registra trazas de ubicación. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"id":"22222222-2222-4222-8222-222222222222","name":"Casa","icon":"home","location":null,"auto_activation":false,"allowed_activity_types":["ESTIRAMIENTO"],"version":1,"updated_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **412** | Precondición If-Match no vigente | `{"error":{"code":"VERSION_CONFLICT","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #18

**Responsable: Valentina  |  DELETE /contexts/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /contexts/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | DELETE |
| **Descripción** | Elimina un contexto propio identificado por UUID. |
| **URL completa** | https://[dominio]/api/v1/contexts/{id} |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>`; If-Match: "`<version>`" |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 204 sin cuerpo al eliminar; requiere If-Match válido. |
| **Reglas y validaciones** | Eliminar el contexto y sus coordenadas persistidas; si era el contexto activo, limpiar la selección. No realiza PATCH ni admite cuerpo. 412 VERSION_CONFLICT cuando If-Match no corresponde. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **204** | Operación completada sin cuerpo | `(sin cuerpo)` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **412** | Precondición If-Match no vigente | `{"error":{"code":"VERSION_CONFLICT","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #19

**Responsable: Valentina  |  GET /me/active-context**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/active-context |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta el modo contexto activo. |
| **URL completa** | https://[dominio]/api/v1/me/active-context |
| **Parámetros de entrada** | No tiene parámetros de ruta ni de consulta. Método GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:ActiveContext}. Devuelve la selección vigente, incluida fuente y momento de ocurrencia; es una operación exclusivamente de lectura. |
| **Reglas y validaciones** | LOCATION exige contexto propio con activación automática habilitada; no envía coordenadas. Un evento atrasado se registra sin reemplazar una selección posterior. Revocar ubicación desactiva la activación automática. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"context_id":"22222222-2222-4222-8222-222222222222","source":"MANUAL","occurred_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #20

**Responsable: Valentina  |  POST /me/active-context/events**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/active-context/events |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Registra selección manual o llegada a contexto. |
| **URL completa** | https://[dominio]/api/v1/me/active-context/events |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {event_id:UUID, occurred_at:instant, context_id:UUID\|null, source:MANUAL\|LOCATION}. Todos los campos son obligatorios salvo que context_id admite null. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Ack}. Devuelve aceptación del evento de contexto con event_id estable; no entrega ActiveContext por POST. |
| **Reglas y validaciones** | LOCATION exige contexto propio con activación automática habilitada; no envía coordenadas. Un evento atrasado se registra sin reemplazar una selección posterior. Revocar ubicación desactiva la activación automática. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","received_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Conflicto de operación | `{"error":{"code":"INVALID_STATE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #21

**Responsable: Viviana  |  GET /rules**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /rules |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta la lista paginada de reglas de uso. |
| **URL completa** | https://[dominio]/api/v1/rules |
| **Parámetros de entrada** | Query opcional: enabled?:boolean, limit?:integer (1..100), cursor?:string. GET no acepta RuleInput ni operation_id. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Rule[], pagination:Pagination}. No crea ni modifica reglas. |
| **Reglas y validaciones** | Reglas por tipo (Anexo A.3): LONG_SESSION requiere max_minutes>0 y rest_minutes>=0; FREQUENT_USE requiere max_usage_minutes>0 y window_minutes>0. El uso frecuente se calcula por segundos de utilización acumulada en la ventana móvil por aplicación, no por cantidad de aperturas. apps no vacías y sin duplicados. Rechazar parámetros incompatibles (422 VALIDATION_ERROR). Cada regla se aplica a cada app por separado; si varias coinciden se registra una única intervención con todos los matched_rule_ids (RF-06/RF-08), sin prioridad universal inventada. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":[{"id":"22222222-2222-4222-8222-222222222222","type":"LONG_SESSION","app_packages":["com.app.ejemplo"],"enabled":true,"max_minutes":30,"rest_minutes":5,"version":1,"updated_at":"2026-10-09T15:00:00Z"}],"pagination":{"next_cursor":null,"has_more":false}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_CURSOR","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #22

**Responsable: Viviana  |  POST /rules**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /rules |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Crea una regla de uso vinculada al usuario. |
| **URL completa** | https://[dominio]/api/v1/rules |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | RuleInput + operation_id. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 201 {data:Rule}; reintentos idénticos por operation_id recuperan la regla creada sin duplicarla. |
| **Reglas y validaciones** | Reglas por tipo (Anexo A.3): LONG_SESSION requiere max_minutes>0 y rest_minutes>=0; FREQUENT_USE requiere max_usage_minutes>0 y window_minutes>0. El uso frecuente se calcula por segundos de utilización acumulada en la ventana móvil por aplicación, no por cantidad de aperturas. apps no vacías y sin duplicados. Rechazar parámetros incompatibles (422 VALIDATION_ERROR). Cada regla se aplica a cada app por separado; si varias coinciden se registra una única intervención con todos los matched_rule_ids (RF-06/RF-08), sin prioridad universal inventada. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **201** | Recurso creado | `{"data":{"id":"22222222-2222-4222-8222-222222222222","type":"LONG_SESSION","app_packages":["com.app.ejemplo"],"enabled":true,"max_minutes":30,"rest_minutes":5,"version":1,"updated_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Conflicto de operación | `{"error":{"code":"INVALID_STATE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #23

**Responsable: Viviana  |  PATCH /rules/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /rules/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | PATCH |
| **Descripción** | Actualiza parcialmente una regla de uso propia mediante If-Match. |
| **URL completa** | https://[dominio]/api/v1/rules/{id} |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>`; If-Match: "`<version>`" |
| **Cuerpo de solicitud** | Objeto parcial no vacío de RuleInput; se transmite exclusivamente por PATCH, con If-Match: "`<version>`". |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Rule}, con versión actualizada tras aplicar el PATCH. |
| **Reglas y validaciones** | Pausar y reactivar mediante enabled=false/true; PATCH exige subconjunto no vacío e If-Match. Validar el estado final conforme a Anexo A.3. Cambiar el tipo requiere campos completos del nuevo tipo y retirar parámetros incompatibles. FREQUENT_USE compara el uso efectivo acumulado por aplicación en window_minutes con max_usage_minutes*60, sin recurrir a max_openings. Al sincronizar, conservar versión local y reevaluar reglas vigentes. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"id":"22222222-2222-4222-8222-222222222222","type":"LONG_SESSION","app_packages":["com.app.ejemplo"],"enabled":true,"max_minutes":30,"rest_minutes":5,"version":1,"updated_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **412** | Precondición If-Match no vigente | `{"error":{"code":"VERSION_CONFLICT","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #24

**Responsable: Viviana  |  DELETE /rules/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /rules/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | DELETE |
| **Descripción** | Elimina una regla propia por UUID. |
| **URL completa** | https://[dominio]/api/v1/rules/{id} |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>`; If-Match: "`<version>`" |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 204 sin cuerpo; no modifica campos ni acepta un cuerpo PATCH. |
| **Reglas y validaciones** | Elimina exclusivamente la regla del usuario y cesa su evaluación futura, sin borrar intervenciones históricas. Requiere If-Match; 412 VERSION_CONFLICT en discrepancia. |
| **Trazabilidad SRS** | Trazabilidad: RF-04 a RF-06, RF-08, RF-17, RNF-14, RNF-15 y RNF-19; OTR-03 y OTR-06 para información y consentimiento de ubicación. app_package identifica un paquete Android; el inventario completo de apps instaladas se obtiene localmente. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **204** | Operación completada sin cuerpo | `(sin cuerpo)` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **412** | Precondición If-Match no vigente | `{"error":{"code":"VERSION_CONFLICT","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #25 — Implementado en backend

**Responsable: Andrés  |  POST /usage-events/batch**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /usage-events/batch |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Sincroniza eventos de uso conservando UUID idempotente. |
| **URL completa** | https://[dominio]/api/v1/usage-events/batch |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {events:UsageEvent[]} con 1 a 100 elementos. Cada UsageEvent conserva event_id (UUID), config_version y un local_intervention_id opcional que identifica la intervención ya mostrada localmente. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{results:BatchResult[]}}. BatchResult incluye event_id, status:ACCEPTED\|DUPLICATE\|REJECTED, ack:Ack\|null, intervention_id:UUID\|null, local_intervention_id:UUID\|null y error\|null. Una respuesta por evento en el mismo orden; intervención reconciliada sin nueva notificación. |
| **Reglas y validaciones** | El cliente persiste cada evento y su UUID hasta confirmación. El servidor aplica idempotencia por usuario+event_id, reevalúa la configuración vigente frente a la versión usada localmente, persiste diferencias y crea/reutiliza una sola intervención. Devuelve mapeo local_intervention_id→intervention_id para operaciones dependientes. Lote inválido: 422; JSON ilegible: 400; errores particulares van en results. No mostrar dos veces intervenciones previamente presentadas. |
| **Trazabilidad SRS** | Trazabilidad: RF-11, RF-12, RF-15, RF-17, RNF-08, RNF-09, RNF-10, RNF-15 y RNF-17. Sesiones monitoreadas y reintentos deben conservar UUID estable; el cliente presenta intervenciones locales en <=2 s cuando detecta la condición y el servidor reevalúa sin notificar por duplicado. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"results":[{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","ack":{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","received_at":"2026-10-09T15:00:00Z"},"error":null,"local_intervention_id":"44444444-4444-4444-8444-444444444444","intervention_id":"22222222-2222-4222-8222-222222222222"}]}}` |
| **400** | JSON malformado | `{"error":{"code":"INVALID_JSON","message":"El cuerpo JSON no se puede interpretar","details":[],"request_id":"req_ejemplo"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Reservado para conflictos indivisibles del lote. La versión actual carece de una operación de lote con estado propio | `{"error":{"code":"INVALID_STATE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

### Ingesta, evaluación y reconciliación

- El servidor valida el sobre y todos los UUID de correlación antes de escribir. Un defecto de sobre o un UUID ausente o inválido rechaza el lote con 422. Un defecto de un evento correlacionable produce HTTP 200 y una fila `REJECTED` con `ack:null` y `error:{code,field?}`; los eventos válidos del mismo lote se confirman. En #25, los conflictos de identidad o referencia local pertenecen al evento y usan `IDEMPOTENCY_CONFLICT` en esa fila, incluida la colisión contemplada en A.1. HTTP 409 queda reservado para futuros conflictos indivisibles del lote. Un fallo inesperado devuelve 500 y revierte la transacción.
- Prevalece la primera entrada válida para cada identidad `(usuario,event_id)` en el orden de solicitud. Los eventos nuevos se evalúan por `occurred_at` ascendente y UUID ascendente como desempate; la respuesta mantiene el orden de entrada. El reintento equivalente devuelve `DUPLICATE`, el `received_at` persistido y la misma referencia definitiva, incluso si es nula. El UUID local corresponde a un solo evento por usuario. Una referencia histórica ambigua o cuyo mapeo original sea irrecuperable se rechaza individualmente con `INVALID_STATE`.
- El servidor reevalúa reglas vigentes habilitadas por aplicación. El contexto activo se conserva como referencia cuando es aplicable al instante; `Rule` se configura por aplicación. `LONG_SESSION` suma el uso sin contar el descanso; un descanso igual o superior a `rest_minutes` inicia una secuencia nueva. `FREQUENT_USE` evalúa por aplicación la ventana móvil anclada en `occurred_at`. La ingesta tardía conserva la ocurrencia original, considera solo eventos hasta la posición temporal evaluada y deja intactas las intervenciones y concesiones ya persistidas.
- Una sesión dentro del intervalo aporta todos sus `usage_seconds` y una sesión fuera aporta cero. Para un recorte parcial se estima el consumo proporcionalmente a la duración recortada. Por app, #25 calcula la mínima ocupación temporal compatible con los consumos y los intervalos recortados, usando fracciones exactas de microsegundos. Las sesiones de uso completo aportan la medida de su unión. Las sesiones de uso parcial pueden producir una cota inferior del modelo. Se conservan todos los eventos y se registra el solapamiento. La estimación proporcional conserva el total de cada sesión en intervalos complementarios. Las cotas combinadas pueden variar según la partición. El límite compartido suma por aplicación.
- El límite compartido evalúa el día lógico que contiene `occurred_at`, usando el grupo, la hora de reinicio y la zona aplicables. Se activa al alcanzar o exceder el umbral base más las recompensas confirmadas y persistidas del usuario en ese día, otorgadas hasta el instante evaluado inclusive. La elegibilidad se valida al otorgar la recompensa. #25 consume el saldo confirmado sin recalificar concesiones ni corregir registros históricos, incluidos los otorgamientos que #38 pueda realizar fuera de RF-07. Las decisiones sin recompensa quedan fuera del saldo. #13 y #25 comparten la fuente de minutos confirmados y mantienen sus respectivos cortes temporales y criterios de atribución de uso. La recepción se utiliza para el acuse.
- Una intervención reúne todas las causas de la evaluación de servidor. `PENDING`, `POSTPONED`, `PAUSE_ACCEPTED` mientras espera la pausa o esta sigue en curso, y `LIMITED` hasta su frontera contractual inhiben un disparo redundante de la misma app. Al resolverse, una condición satisfecha puede generar una intervención nueva. Un evento inhibido conserva `intervention_id:null`; la reutilización de un ID definitivo se reserva al reintento del mismo evento. La intervención nueva comienza en `PENDING`, con cero aplazamientos, fechas de acción nulas, decisiones de recompensa vacías y `applied_level` provisional igual a `requested_level`. #31 registra acciones y #54 registra evidencia y resultado de entrega.
- `ACCEPTED` con `local_intervention_id` informado e `intervention_id:null` confirma de forma definitiva la ingesta sin recurso de destino. Android debe cerrar esa conciliación y resolver las dependencias sin fabricar identificadores ni reclasificar automáticamente una pausa como manual. Si el servidor aporta el único disparador, registra el recurso sin entrega ni notificación retroactiva. Una causa local histórica puede reconciliarse si existe evidencia persistida verificable. El payload v1.6 solo identifica la intervención local; una revisión distinta, por sí sola, es insuficiente para atribuirle causas.
- Se preservan la versión de Android, la revisión observada del servidor, las causas evaluadas y las incertidumbres detectables. Editar o cancelar una pendiente conserva el instante de vigencia del valor efectivo cuando se conoce. Al aplicar una pendiente se conserva su fecha de entrada en vigor, aunque se materialice más tarde. Una discrepancia entre revisiones por sí sola no impide usar la configuración verificable. Cuando la zona o el límite de origen ya no se pueden verificar, se conserva el evento y se omite únicamente el disparo por límite. RNF-15 queda pendiente en esos casos. Las reglas se reevalúan según #23.
- **Propuesta para revisión.** Añadir `local_evaluation?: {schema_version:1, matched_rules:{id:UUID,version:integer}[], daily_limit?:{version:integer,logical_day:date}}`, vinculado al `event_id`, `local_intervention_id` y `config_version` del evento. Exigir ID local, al menos un disparador, revisiones enteras positivas y reglas propias sin repetir. El backend cotejaría esas revisiones y el día lógico con configuración verificable, la app y el uso observado. Android conservaría la evidencia en su cola estable. Los clientes v1.6 mantendrían la conciliación actual; las recompensas seguirían sujetas a validación independiente del servidor.

Ejemplo de HTTP 200 sin recurso definitivo y con un conflicto individual en el mismo lote:

```json
{"data":{"results":[
  {"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","ack":{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","received_at":"2026-10-09T15:05:00Z"},"intervention_id":null,"local_intervention_id":"44444444-4444-4444-8444-444444444444","error":null},
  {"event_id":"22222222-2222-4222-8222-222222222222","status":"REJECTED","ack":null,"intervention_id":null,"local_intervention_id":null,"error":{"code":"IDEMPOTENCY_CONFLICT","field":"event_id"}}
]}}
```

## Contrato #26

**Responsable: Andrés  |  GET /usage-events**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /usage-events |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Devuelve sesiones de uso registradas. |
| **URL completa** | https://[dominio]/api/v1/usage-events |
| **Parámetros de entrada** | Query obligatoria: from:instant, to:instant; opcional app_package?:PackageName, limit?:integer (1..100), cursor?:string. Intervalo [from,to), GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 lista de UsageEvent persistidos con received_at:instant. |
| **Reglas y validaciones** | Rango obligatorio [from,to), paginación y acceso solo al titular. Uso y sesiones son eventos originales deduplicados por event_id; el cliente mantiene pendientes no sincronizados fuera de esta consulta. |
| **Trazabilidad SRS** | Trazabilidad: RF-11, RF-12, RF-15, RF-17, RNF-08, RNF-09, RNF-10, RNF-15 y RNF-17. Sesiones monitoreadas y reintentos deben conservar UUID estable; el cliente presenta intervenciones locales en <=2 s cuando detecta la condición y el servidor reevalúa sin notificar por duplicado. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":[{"event_id":"11111111-1111-4111-8111-111111111111","occurred_at":"2026-10-09T15:00:00Z","app_package":"com.app.ejemplo","session_started_at":"2026-10-09T14:30:00Z","session_ended_at":"2026-10-09T15:00:00Z","usage_seconds":1800,"openings":1,"config_version":1,"received_at":"2026-10-09T15:00:00Z"}],"pagination":{"next_cursor":null,"has_more":false}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_CURSOR","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #27 — Implementado en backend

**Responsable: Andrés  |  GET /usage/weekly-averages**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /usage/weekly-averages |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Promedio diario de uso por aplicación durante siete días. |
| **URL completa** | https://[dominio]/api/v1/usage/weekly-averages |
| **Parámetros de entrada** | Query: Sin cuerpo; ?app_package=`<package>` repetible opcional. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{from:instant, to:instant, apps:[{app_package:string, average_daily_seconds:number, observed_days:integer, coverage:COMPLETE\|PARTIAL\|UNKNOWN}]}}. |
| **Reglas y validaciones** | Últimos siete días lógicos completos; orden descendente por promedio, empate por paquete. Promedios de cobertura parcial se identifican y no se presentan como mediciones completas (D09). |
| **Trazabilidad SRS** | Trazabilidad: RF-11, RF-12, RF-15, RF-17, RNF-08, RNF-09, RNF-10, RNF-15 y RNF-17. Sesiones monitoreadas y reintentos deben conservar UUID estable; el cliente presenta intervenciones locales en <=2 s cuando detecta la condición y el servidor reevalúa sin notificar por duplicado. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"from":"2026-10-01T03:00:00Z","to":"2026-10-08T03:00:00Z","apps":[{"app_package":"com.app.ejemplo","average_daily_seconds":3500,"observed_days":7,"coverage":"COMPLETE"}]}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_QUERY","message":"Los parámetros de consulta no son válidos","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #28

**Responsable: Camilo, Andrés, Viviana y Valentina  |  GET /me/sync-state**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/sync-state |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Entrega instantánea global para reconciliar cliente Android. |
| **URL completa** | https://[dominio]/api/v1/me/sync-state |
| **Parámetros de entrada** | No tiene parámetros de ruta ni de consulta. Método GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{settings:UserSettings,daily_limit:DailyLimit,contexts:Context[],active_context:ActiveContext,rules:Rule[],rules_state:RulesState,exercise_preferences:ExercisePreference[],config_version:integer,server_time:instant,day:Day}}. config_version es una revisión global monotónica e identifica una instantánea completa y coherente que Android guarda de forma protegida. |
| **Reglas y validaciones** | Entrega configuración efectiva apta para cache local protegida, identificada por config_version. El cliente aplica local-first según RNF-09 y sincroniza operaciones por dependencias con UUID estable conforme a RNF-08, tras recuperar conectividad y sesión válida. La lectura no realiza sincronización ni acepta cursor. Reglas de zona horaria y frontera diaria según RNF-15 y ADR-0001. |
| **Trazabilidad SRS** | Trazabilidad: RF-11, RF-12, RF-15, RF-17, RNF-08, RNF-09, RNF-10, RNF-15 y RNF-17. Sesiones monitoreadas y reintentos deben conservar UUID estable; el cliente presenta intervenciones locales en <=2 s cuando detecta la condición y el servidor reevalúa sin notificar por duplicado. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"settings":{"intervention_level":"SUAVE","time_zone":"America/Santiago","version":1,"updated_at":"2026-10-09T15:00:00Z","pending":null},"daily_limit":{"app_packages":["com.app.ejemplo"],"base_minutes":60,"reset_time":"00:00","active_break_extensions_enabled":true,"max_daily_extensions":2,"version":1,"updated_at":"2026-10-09T15:00:00Z","pending":null},"contexts":[{"id":"22222222-2222-4222-8222-222222222222","name":"Casa","icon":"home","location":null,"auto_activation":false,"allowed_activity_types":["ESTIRAMIENTO"],"version":1,"updated_at":"2026-10-09T15:00:00Z"}],"active_context":{"context_id":"22222222-2222-4222-8222-222222222222","source":"MANUAL","occurred_at":"2026-10-09T15:00:00Z"},"rules":[{"id":"22222222-2222-4222-8222-222222222222","type":"LONG_SESSION","app_packages":["com.app.ejemplo"],"enabled":true,"max_minutes":30,"rest_minutes":5,"version":1,"updated_at":"2026-10-09T15:00:00Z"}],"rules_state":{"day":{"logical_day":"2026-10-09","starts_at":"2026-10-09T03:00:00Z","ends_at":"2026-10-10T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"},"base_minutes":60,"extra_minutes":5,"effective_minutes":65,"used_seconds":2400,"remaining_seconds":1500,"extension_count":1,"max_daily_extensions":2,"compliant_days":7,"rules":[{"id":"22222222-2222-4222-8222-222222222222","type":"LONG_SESSION","app_packages":["com.app.ejemplo"],"enabled":true,"max_minutes":30,"rest_minutes":5,"version":1,"updated_at":"2026-10-09T15:00:00Z"}]},"exercise_preferences":[{"exercise_id":"33333333-3333-4333-8333-333333333333","sets":1,"active_seconds":null,"rest_seconds":0,"allowed_context_ids":[],"excluded":false,"estimated_duration_seconds":20,"version":1,"updated_at":"2026-10-09T15:00:00Z"}],"config_version":1,"server_time":"2026-10-09T15:00:00Z","day":{"logical_day":"2026-10-09","starts_at":"2026-10-09T03:00:00Z","ends_at":"2026-10-10T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"}}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #29

**Responsable: Andrés  |  GET /interventions**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /interventions |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Lista las intervenciones del usuario. |
| **URL completa** | https://[dominio]/api/v1/interventions |
| **Parámetros de entrada** | Query obligatoria: from:instant, to:instant; opcionales state?:InterventionState, limit?:integer, cursor?:string. Intervalo [from,to); GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Intervention[], pagination:Pagination}, restringida al propietario. |
| **Reglas y validaciones** | Filtrar por fecha de creación; propietario autenticado. Registrar todos los resultados exigidos por RF-16, incluidos aplazamientos y origen de recompensas. |
| **Trazabilidad SRS** | Trazabilidad: RF-03, RF-08, RF-12 a RF-16, R-09, RNF-09, RNF-10 y RNF-19. Android aplica notificación, overlay o limitación según permisos. RF-14 define limitación voluntaria por el resto del día hasta day.ends_at; RF-03 no prescribe por sí mismo un bloqueo separado «hasta completar pausa». |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":[{"id":"22222222-2222-4222-8222-222222222222","usage_event_id":"11111111-1111-4111-8111-111111111111","app_package":"com.app.ejemplo","matched_rule_ids":["22222222-2222-4222-8222-222222222222"],"daily_limit_triggered":true,"requested_level":"SUAVE","applied_level":"SUAVE","state":"PENDING","postponements":0,"resume_at":null,"limited_until":null,"created_at":"2026-10-09T15:00:00Z","reward_decisions":[]}],"pagination":{"next_cursor":null,"has_more":false}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_CURSOR","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

En #29 y #30, `reward_decisions` conserva las decisiones originales y luego incluye como
`GRANTED` las concesiones persistidas de pausas vinculadas y completadas o de giros de
premio aceptados y sin descarte cuando falte una decisión válida del mismo propietario,
origen e intervención. La recuperación ordena esas concesiones por instante y UUID
y deja intactos los datos persistidos.

## Contrato #30

**Responsable: Andrés  |  GET /interventions/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /interventions/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Gestiona o consulta el recurso propio identificado por UUID. |
| **URL completa** | https://[dominio]/api/v1/interventions/{id} |
| **Parámetros de entrada** | id (path, UUID obligatorio de intervención propia). GET sin cuerpo, sin filtros de lista ni cursor. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Intervention}, exclusivamente la intervención indicada por id. |
| **Reglas y validaciones** | Consultar por UUID y propietario autenticado. Devolver los resultados persistidos exigidos por RF-16, incluidos aplazamientos y origen de recompensas. |
| **Trazabilidad SRS** | Trazabilidad: RF-03, RF-08, RF-12 a RF-16, R-09, RNF-09, RNF-10 y RNF-19. Android aplica notificación, overlay o limitación según permisos. RF-14 define limitación voluntaria por el resto del día hasta day.ends_at; RF-03 no prescribe por sí mismo un bloqueo separado «hasta completar pausa». |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"id":"22222222-2222-4222-8222-222222222222","usage_event_id":"11111111-1111-4111-8111-111111111111","app_package":"com.app.ejemplo","matched_rule_ids":["22222222-2222-4222-8222-222222222222"],"daily_limit_triggered":true,"requested_level":"SUAVE","applied_level":"SUAVE","state":"PENDING","postponements":0,"resume_at":null,"limited_until":null,"created_at":"2026-10-09T15:00:00Z","reward_decisions":[]}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #31

**Responsable: Andrés  |  POST /interventions/{id}/events**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /interventions/{id}/events |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Aplica aplazamiento, aceptación, cancelación o limitación. |
| **URL completa** | https://[dominio]/api/v1/interventions/{id}/events |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {event_id:UUID, occurred_at:instant, action:ACCEPT_PAUSE\|POSTPONE\|IGNORE\|CANCEL\|LIMIT_APP, applied_level?:Level}. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{ack:Ack, intervention:Intervention}}. |
| **Reglas y validaciones** | Acciones registradas con event_id UUID estable y occurred_at original. El servidor valida estado, idempotencia y propiedad. POSTPONE concede 300 segundos hasta dos veces. Después de dos aplazamientos, las únicas acciones nuevas de este endpoint son ACCEPT_PAUSE y LIMIT_APP. Un premio raro válido puede aceptarse mediante #40. Si la intervención fue mostrada offline, el cliente espera su reconciliación desde #25 antes de publicar eventos dependientes. |
| **Trazabilidad SRS** | Trazabilidad: RF-03, RF-08, RF-12 a RF-16, R-09, RNF-09, RNF-10 y RNF-19. Android aplica notificación, overlay o limitación según permisos. RF-14 define limitación voluntaria por el resto del día hasta day.ends_at; RF-03 no prescribe por sí mismo un bloqueo separado «hasta completar pausa». |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Primer POSTPONE ocurrido a las 14:59 UTC | `{"data":{"ack":{"event_id":"33333333-3333-4333-8333-333333333333","status":"ACCEPTED","received_at":"2026-10-09T15:00:00Z"},"intervention":{"id":"22222222-2222-4222-8222-222222222222","usage_event_id":"11111111-1111-4111-8111-111111111111","app_package":"com.app.ejemplo","matched_rule_ids":["22222222-2222-4222-8222-222222222222"],"daily_limit_triggered":true,"requested_level":"SUAVE","applied_level":"SUAVE","state":"POSTPONED","postponements":1,"resume_at":"2026-10-09T15:04:00Z","limited_until":null,"created_at":"2026-10-09T14:58:00Z","reward_decisions":[]}}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Límite de aplazamientos alcanzado | `{"error":{"code":"POSTPONE_LIMIT_REACHED","message":"No se permiten más aplazamientos","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Acción incompatible con el estado | `{"error":{"code":"INVALID_STATE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **409** | UUID reutilizado con otra petición (A.1) | `{"error":{"code":"IDEMPOTENCY_CONFLICT","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

### Implementación de #31 en backend

En `occurred_at`, #31 valida la sintaxis textual antes de convertir el instante. Exige fecha
extendida, separador `T` o `t`, segundos y sufijo `Z` conforme al perfil UTC del anexo A.1.
La fracción opcional usa punto y debe ser representable en microsegundos. El conversor existente
valida el calendario y conserva su limitación previa para segundos intercalares.

El tipo compartido `Instant` permite variantes fuera de ese perfil al delegar la sintaxis en
Pydantic. La validación estricta se aplica solo a #31. Pueden verse afectados por esa
permisividad los filtros de intervenciones, métricas, pausas e historial de uso y los eventos
de contexto, consentimiento, ruleta, cobertura y creación de pausas. Para extender el cambio,
coordinar con sus responsables, medir qué variantes envían los clientes y añadir pruebas de
compatibilidad antes de adoptar el tipo estricto en cada consumidor.

La ficha exige validar el estado y A.4 enumera los estados. La matriz aplicada sigue los estados abiertos de #39 y #40. Las restricciones corresponden a acciones nuevas de #31.

| Estado de origen | Acciones y destino |
| --- | --- |
| PENDING o POSTPONED con 0 o 1 aplazamientos | ACCEPT_PAUSE → PAUSE_ACCEPTED, POSTPONE → POSTPONED, IGNORE → IGNORED, CANCEL → CANCELLED, LIMIT_APP → LIMITED |
| PENDING o POSTPONED con 2 aplazamientos | ACCEPT_PAUSE → PAUSE_ACCEPTED o LIMIT_APP → LIMITED |
| PAUSE_ACCEPTED, PAUSE_COMPLETED, PRIZE_ACCEPTED, IGNORED, CANCELLED o LIMITED | Ninguna acción nueva de #31 |

- Cada POSTPONE incrementa el contador una vez y fija `resume_at = occurred_at + 300 s`. Se admiten acciones antes de la reanudación. Las demás acciones de #31 limpian `resume_at` y conservan el contador conforme a A.4. El tercer POSTPONE en estado abierto devuelve POSTPONE_LIMIT_REACHED. Para las demás incompatibilidades se usa INVALID_STATE, como en ruleta.
- `applied_level` actualiza el nivel efectivamente aplicado si se envía. Al omitirlo se conserva el anterior. El nivel solicitado, las decisiones de recompensa y el balance diario se conservan.
- La migración 0011 agrega `evento_intervencion` para conservar acción, instante, destino y nivel opcional. El bloqueo transaccional por usuario de #39 y #40 precede a la lectura. El acuse en `operacion_idempotente`, el evento y el cambio de estado se confirman juntos. Para el mismo usuario y UUID se compara el contenido original, incluida la omisión del nivel. El reintento idéntico devuelve DUPLICATE, la recepción original y la intervención actual, incluso tras otra acción. A.4 deja abierta la versión de la intervención en el reintento y se sigue el criterio de #40.
- LIMIT_APP fija `limited_until` en el final exclusivo del día lógico de `occurred_at` (RF-14, RNF-15), aunque ya haya pasado al sincronizar. Se consideran zona y reinicio guardados y los cambios pendientes vigentes en ese instante (D07). Si se sobrescribió una configuración anterior, su zona o reinicio pueden haberse perdido y el final calculado puede diferir del histórico exigido por RF-14.
- El backend exige una intervención propia persistida. Android publica la acción sobre el ID definitivo obtenido por #25. #54 registra la entrega y #38 corresponde al resultado de la pausa, según A.8. El alcance de #31 termina en la acción del usuario.

**Coherencia de estado.** Andrés autorizó la corrección de `resume_at` en #40 con el alcance limitado a la coherencia de Intervention según A.4. Se mantienen las reglas funcionales de la ruleta. La aprobación colectiva queda sujeta a la revisión del PR. Los registros históricos quedan fuera de la corrección y pueden conservar fechas obsoletas.

## Contrato #32

**Responsable: Camilo  |  GET /exercises**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /exercises |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Catálogo de ejercicios autorizados y filtrables. |
| **URL completa** | https://[dominio]/api/v1/exercises |
| **Parámetros de entrada** | Query opcional: difficulty?:integer, context_id?:UUID, requires_camera?:boolean, excluded?:boolean, limit?:integer (1..100), cursor?:string. GET paginado y sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Exercise[], pagination:Pagination}. Solo lista ejercicios y preferencias de exclusión aplicables; el detalle y la configuración efectiva individual pertenecen al GET #33. |
| **Reglas y validaciones** | Sin excluded se devuelven solo habilitados para el usuario. excluded=true lista los excluidos. Un ejercicio excluido sigue siendo consultable por id para permitir reactivarlo. |
| **Trazabilidad SRS** | Trazabilidad: RF-18 a RF-21, RF-25, RNF-01, RNF-02, RNF-18, RNF-19, OTR-10 y OTR-11. El catálogo exige, antes de publicarse, contenido de seguridad verificado y revisión documentada por al menos DOS integrantes del equipo; cada ficha debe asociarse a una fuente de actividad física o movilidad. Es obligatorio excluir ejercicios no verificados. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":[{"id":"33333333-3333-4333-8333-333333333333","name":"Estiramiento de cuello","category":"ESTIRAMIENTO","pause_types":["ESTIRAMIENTO_RAPIDO"],"difficulty":1,"compatible_context_ids":[],"requires_camera":false,"sets":1,"repetitions":5,"active_seconds":null,"seconds_per_rep_estimate":4,"rest_seconds":0,"steps":["Mover lentamente sin dolor"],"safety":{"space_required":"Espacio despejado","precautions":["Evitar movimientos bruscos"],"stop_if":["Dolor","Mareo"],"alternative_exercise_id":null,"reference":"Fuente de movilidad validada","reviewed":true},"estimated_duration_seconds":20}],"pagination":{"next_cursor":null,"has_more":false}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_CURSOR","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #33

**Responsable: Camilo  |  GET /exercises/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /exercises/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Gestiona o consulta el recurso propio identificado por UUID. |
| **URL completa** | https://[dominio]/api/v1/exercises/{id} |
| **Parámetros de entrada** | id (path, UUID obligatorio del ejercicio). Sin filtros de lista ni parámetros de consulta. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{exercise:Exercise, preference:ExercisePreference\|null, effective_configuration:EffectiveExerciseConfiguration, constraints:ExerciseConstraints}}, exclusivamente para el ejercicio solicitado. |
| **Reglas y validaciones** | El ejercicio identificado existe y es consultable aun si el usuario lo ha excluido; permitir reactivación mediante #35. Esta operación no aplica filtros ni paginación del listado #32. |
| **Trazabilidad SRS** | Trazabilidad: RF-18 a RF-21, RF-25, RNF-01, RNF-02, RNF-18, RNF-19, OTR-10 y OTR-11. El catálogo exige, antes de publicarse, contenido de seguridad verificado y revisión documentada por al menos DOS integrantes del equipo; cada ficha debe asociarse a una fuente de actividad física o movilidad. Es obligatorio excluir ejercicios no verificados. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"exercise":{"id":"33333333-3333-4333-8333-333333333333","name":"Estiramiento de cuello","category":"ESTIRAMIENTO","pause_types":["ESTIRAMIENTO_RAPIDO"],"difficulty":1,"compatible_context_ids":[],"requires_camera":false,"sets":1,"repetitions":5,"active_seconds":null,"seconds_per_rep_estimate":4,"rest_seconds":0,"steps":["Mover lentamente sin dolor"],"safety":{"space_required":"Espacio despejado","precautions":["Evitar movimientos bruscos"],"stop_if":["Dolor","Mareo"],"alternative_exercise_id":null,"reference":"Fuente de movilidad validada","reviewed":true},"estimated_duration_seconds":20},"preference":{"exercise_id":"33333333-3333-4333-8333-333333333333","sets":1,"active_seconds":null,"rest_seconds":0,"allowed_context_ids":[],"excluded":false,"estimated_duration_seconds":20,"version":1,"updated_at":"2026-10-09T15:00:00Z"},"effective_configuration":{"sets":1,"repetitions":5,"active_seconds":null,"rest_seconds":0,"estimated_duration_seconds":20},"constraints":{"min_sets":1,"max_sets":3,"min_active_seconds":null,"max_active_seconds":null,"max_rest_seconds":60}}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #34

**Responsable: Camilo  |  GET /me/exercise-preferences/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/exercise-preferences/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta o modifica configuración personalizada del ejercicio. |
| **URL completa** | https://[dominio]/api/v1/me/exercise-preferences/{id} |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:ExercisePreference}. |
| **Reglas y validaciones** | sets>0, rest_seconds>=0. En ejercicio por tiempo active_seconds>0; en ejercicio por repeticiones active_seconds=null y se conservan las repeticiones del catálogo. Contextos propios y compatibles. PUT excluded=true excluye; false reactiva. |
| **Trazabilidad SRS** | Trazabilidad: RF-18 a RF-21, RF-25, RNF-01, RNF-02, RNF-18, RNF-19, OTR-10 y OTR-11. El catálogo exige, antes de publicarse, contenido de seguridad verificado y revisión documentada por al menos DOS integrantes del equipo; cada ficha debe asociarse a una fuente de actividad física o movilidad. Es obligatorio excluir ejercicios no verificados. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"exercise_id":"33333333-3333-4333-8333-333333333333","sets":1,"active_seconds":null,"rest_seconds":0,"allowed_context_ids":[],"excluded":false,"estimated_duration_seconds":20,"version":1,"updated_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #35

**Responsable: Camilo  |  PUT /me/exercise-preferences/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/exercise-preferences/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | PUT |
| **Descripción** | Consulta o modifica configuración personalizada del ejercicio. |
| **URL completa** | https://[dominio]/api/v1/me/exercise-preferences/{id} |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>`; If-Match: "`<version>`" |
| **Cuerpo de solicitud** | {sets:integer, active_seconds:integer\|null, rest_seconds:integer, allowed_context_ids:UUID[], excluded:boolean}, con If-Match. GET inicial devuelve valores del catálogo con version=0 y ETag: "0"; la primera escritura exige If-Match: "0". |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:ExercisePreference}. |
| **Reglas y validaciones** | sets>0, rest_seconds>=0. En ejercicio por tiempo active_seconds>0; en ejercicio por repeticiones active_seconds=null y se conservan las repeticiones del catálogo. Contextos propios y compatibles. PUT excluded=true excluye; false reactiva. |
| **Trazabilidad SRS** | Trazabilidad: RF-18 a RF-21, RF-25, RNF-01, RNF-02, RNF-18, RNF-19, OTR-10 y OTR-11. El catálogo exige, antes de publicarse, contenido de seguridad verificado y revisión documentada por al menos DOS integrantes del equipo; cada ficha debe asociarse a una fuente de actividad física o movilidad. Es obligatorio excluir ejercicios no verificados. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"exercise_id":"33333333-3333-4333-8333-333333333333","sets":1,"active_seconds":null,"rest_seconds":0,"allowed_context_ids":[],"excluded":false,"estimated_duration_seconds":20,"version":1,"updated_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **412** | Precondición If-Match no vigente | `{"error":{"code":"VERSION_CONFLICT","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #36

**Responsable: Camilo  |  POST /pauses**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /pauses |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Inicia o lista pausas activas según método. |
| **URL completa** | https://[dominio]/api/v1/pauses |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {operation_id:UUID, local_pause_id:UUID, occurred_at:instant, intervention_id?:UUID, context_id:UUID\|null, pause_type?:PauseType, spin_id?:UUID, exercise_id?:UUID, verification_method:MANUAL\|MEDIAPIPE, config_version:integer}. Identificadores UUID persistentes; exactamente uno entre pause_type, spin_id y exercise_id. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 201 {data:Pause}; un reintento de operation_id retorna 200 {data:Pause} con mismos id, spin_id, effective_configuration y estimated_duration_seconds. Si proviene de giro 3 ACTIVITY, ambos campos de duración reflejan x2. |
| **Reglas y validaciones** | Permitir pausa local offline con catálogo y configuración cacheados, local_pause_id estable y sincronización posterior del evento, intervención y aceptación. spin_id exige Spin propio, aceptado, no descartado, de outcome=ACTIVITY y vinculado a intervention_id. El backend obtiene multiplier del Spin (1 para índices 1 y 2; 2 para índice 3): nunca acepta multiplicadores ni duraciones arbitrarias del cliente. En el tercer giro debe configurar un ejercicio seguro con duración total estimada exactamente igual a 2× la base, adaptando repeticiones, series o active_seconds según corresponda, y congelar effective_configuration y estimated_duration_seconds. Por ejemplo, CAMINAR_UNOS_PASOS de 120 segundos pasa a 240. Cuando no existe alternativa compatible segura responde 409 NO_COMPATIBLE_EXERCISE; no reduce silenciosamente el x2. Un Spin crea como máximo una pausa. Sin spin_id el multiplicador es 1; origin=MANUAL si no hay intervención. Idempotencia por operation_id y usuario+local_pause_id. Los giros requieren conexión. |
| **Trazabilidad SRS** | Trazabilidad: RF-24 a RF-28, RNF-01, RNF-02, RNF-09, RNF-18, RNF-19 y OTR-10/OTR-11. El cliente captura las imágenes solo en memoria para MediaPipe local y registra únicamente resultados derivados. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **201** | Respuesta exitosa conforme al esquema | `{"data":{"id":"66666666-6666-4666-8666-666666666666","local_pause_id":"55555555-5555-4555-8555-555555555555","intervention_id":"99999999-9999-4999-8999-999999999999","spin_id":"88888888-8888-4888-8888-888888888888","origin":"INTERVENTION","exercise_id":"44444444-4444-4444-8444-444444444444","pause_type":"CAMINAR_UNOS_PASOS","context_id":null,"state":"STARTED","started_at":"2026-10-09T15:00:00Z","effective_configuration":{"sets":1,"repetitions":null,"active_seconds":240,"rest_seconds":0,"estimated_duration_seconds":240},"estimated_duration_seconds":240}}` |
| **200** | Reintento idempotente: misma pausa | `{"data":{"id":"66666666-6666-4666-8666-666666666666","local_pause_id":"55555555-5555-4555-8555-555555555555","intervention_id":"99999999-9999-4999-8999-999999999999","spin_id":"88888888-8888-4888-8888-888888888888","origin":"INTERVENTION","exercise_id":"44444444-4444-4444-8444-444444444444","pause_type":"CAMINAR_UNOS_PASOS","context_id":null,"state":"STARTED","started_at":"2026-10-09T15:00:00Z","effective_configuration":{"sets":1,"repetitions":null,"active_seconds":240,"rest_seconds":0,"estimated_duration_seconds":240},"estimated_duration_seconds":240}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Conflicto de operación | `{"error":{"code":"INVALID_STATE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #37

**Responsable: Camilo  |  GET /pauses/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /pauses/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Gestiona o consulta el recurso propio identificado por UUID. |
| **URL completa** | https://[dominio]/api/v1/pauses/{id} |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Pause}. |
| **Reglas y validaciones** | La configuración efectiva se captura al inicio y no cambia si el usuario edita preferencias después. Un ejercicio con cámara debe tener alternativa manual prevista para permitir degradación. |
| **Trazabilidad SRS** | Trazabilidad: RF-24 a RF-28, RNF-01, RNF-02, RNF-09, RNF-18, RNF-19 y OTR-10/OTR-11. El cliente captura las imágenes solo en memoria para MediaPipe local y registra únicamente resultados derivados. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"id":"33333333-3333-4333-8333-333333333333","intervention_id":"22222222-2222-4222-8222-222222222222","origin":"INTERVENTION","exercise_id":"33333333-3333-4333-8333-333333333333","pause_type":"ESTIRAMIENTO_RAPIDO","context_id":null,"state":"STARTED","started_at":"2026-10-09T15:00:00Z","effective_configuration":{"sets":1,"repetitions":5,"active_seconds":null,"rest_seconds":0,"estimated_duration_seconds":20},"estimated_duration_seconds":20}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #38

**Responsable: Camilo  |  POST /pauses/{id}/results**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /pauses/{id}/results |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Sincroniza cumplimiento o error de detección de una pausa. |
| **URL completa** | https://[dominio]/api/v1/pauses/{id}/results |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {event_id:UUID, occurred_at:instant, method:MANUAL\|MEDIAPIPE, outcome:COMPLETED\|ABANDONED\|CANCELLED\|NO_DETECTION\|TECHNICAL_ERROR, repetitions_counted:integer, sets_completed:integer, active_seconds:integer, activity_fulfilled:boolean}. event_id y occurred_at son del hecho original aunque se sincronice posteriormente. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{ack:Ack, pause:Pause, reward_decision:RewardDecision, adaptation:Adaptation}}. La decisión de recompensa puede denegarla; jamás existe concesión provisional local. |
| **Reglas y validaciones** | Se aceptan únicamente resultados derivados, sin fotos, video ni landmarks. Reintentos con el mismo event_id no crean recompensas duplicadas. La pausa completada offline se registra como candidata hasta que el backend confirme la elegibilidad y el cupo de RF-38 mediante transacción atómica. Si se recibe después de cambiar de día, se atribuye al día lógico del occurred_at original sin trasladar minutos al día actual. NO_DETECTION o TECHNICAL_ERROR no completan automáticamente la pausa. |
| **Trazabilidad SRS** | Trazabilidad: RF-24 a RF-28, RNF-01, RNF-02, RNF-09, RNF-18, RNF-19 y OTR-10/OTR-11. El cliente captura las imágenes solo en memoria para MediaPipe local y registra únicamente resultados derivados. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"ack":{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","received_at":"2026-10-09T15:00:00Z"},"pause":{"id":"33333333-3333-4333-8333-333333333333","intervention_id":"22222222-2222-4222-8222-222222222222","origin":"INTERVENTION","exercise_id":"33333333-3333-4333-8333-333333333333","pause_type":"ESTIRAMIENTO_RAPIDO","context_id":null,"state":"COMPLETED","started_at":"2026-10-09T15:00:00Z","effective_configuration":{"sets":1,"repetitions":5,"active_seconds":null,"rest_seconds":0,"estimated_duration_seconds":20},"estimated_duration_seconds":20},"reward_decision":{"granted":true,"reason":"GRANTED","reward":{"id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","source":"PAUSA_ACTIVA","source_id":"33333333-3333-4333-8333-333333333333","logical_day":"2026-10-09","minutes":5,"granted_at":"2026-10-09T15:00:00Z"}},"adaptation":{"observations":5,"compliance_rate":0.8,"decision":"INCREASE","reason":"Cumplimiento suficiente"}}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #39

**Responsable: Viviana  |  POST /interventions/{id}/roulette/spins**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /interventions/{id}/roulette/spins |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Realiza giro o acepta resultado validado de la ruleta. |
| **URL completa** | https://[dominio]/api/v1/interventions/{id}/roulette/spins |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {event_id:UUID, occurred_at:instant}. UUID estable de solicitud de giro; requiere conexión y autorización. El cliente no selecciona ni envía el resultado. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 201 {data:{spin:Spin,ack:Ack}} al generar giro; retransmisión idempotente con el mismo event_id: 200 y el mismo Spin. Spin.prize_probability=0.02 es un valor fijo. Distribución del sorteo en cada giro válido: TIME_PRIZE 6/300 (2 %); cada uno de los seis tipos de pausa 49/300 (16⅓ %). El multiplicador x2 del tercer giro afecta únicamente al resultado. Cuando outcome=ACTIVITY en índice 3, POST /pauses con spin_id aceptado duplica la duración efectiva base del ejercicio; si es TIME_PRIZE, +5 pasa a +10. El multiplicador no altera probabilidades y no se admite como dato libre del cliente. |
| **Reglas y validaciones** | El backend genera y valida de forma atómica el resultado y el índice de giro (1..3), usando un sorteo uniforme e imparcial entre 300 resultados equiprobables: 6 resultados corresponden al premio raro TIME_PRIZE (6/300 = 2 %) y 49 resultados corresponden a cada uno de los seis tipos de pausa ESTIRAMIENTO_RAPIDO, RESET_POSTURA, PAUSA_OCULAR, CAMINAR_UNOS_PASOS, BAJO_IMPACTO y EJERCICIOS_CORTOS (49/300 = 16⅓ % cada uno; los seis suman 294/300 = 98 %). Tras agotar los dos aplazamientos, se pueden seguir generando giros válidos con la misma distribución. Esta distribución es fija en los tres giros, no es configurable ni varía por usuario, contexto, historial ni multiplicador; el tercer giro conserva las probabilidades y multiplier=2 duplica solamente el resultado obtenido (+5→+10 si es premio raro). El servidor debe utilizar selección aleatoria uniforme sin sesgo de redondeo o módulo; cada giro nuevo produce un sorteo nuevo, mientras los reintentos por event_id devuelven exactamente el mismo resultado sin consumir otro giro. Sin conectividad no se generan giros. Cuarto giro: 409 SPIN_LIMIT_REACHED; un nuevo giro descarta el resultado anterior no aceptado. La selección directa de pausa excluye TIME_PRIZE (RF-22 a RF-24, RNF-08 y RNF-09, ADR-0001). Generar un giro conserva el estado y `resume_at` de la intervención (A.4). |
| **Trazabilidad SRS** | Trazabilidad: RF-07, RF-16, RF-22, RF-23 y RF-38. La SRS 2.3 AUTORIZA expresamente extensiones controladas mediante (a) pausa calificable completada +5 minutos si la opción está habilitada y (b) premio raro de ruleta +5 minutos, o +10 en tercer giro. Ambos orígenes comparten el mismo máximo diario. Se elimina la supuesta contradicción D31. El backend no acepta minutos arbitrarios enviados por Android. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **201** | Respuesta exitosa conforme al esquema | `{"data":{"spin":{"id":"33333333-3333-4333-8333-333333333333","intervention_id":"22222222-2222-4222-8222-222222222222","index":3,"multiplier":2,"outcome":"TIME_PRIZE","pause_type":null,"minutes":10,"occurred_at":"2026-10-09T15:00:00Z","validated_at":"2026-10-09T15:00:00Z","accepted":false,"prize_probability":0.02},"ack":{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","received_at":"2026-10-09T15:00:00Z"}}}` |
| **200** | Reintento idempotente: mismo giro | `{"data":{"spin":{"id":"33333333-3333-4333-8333-333333333333","intervention_id":"22222222-2222-4222-8222-222222222222","index":3,"multiplier":2,"outcome":"TIME_PRIZE","pause_type":null,"minutes":10,"occurred_at":"2026-10-09T15:00:00Z","validated_at":"2026-10-09T15:00:00Z","accepted":false,"prize_probability":0.02},"ack":{"event_id":"11111111-1111-4111-8111-111111111111","status":"DUPLICATE","received_at":"2026-10-09T15:00:00Z"}}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Máximo de tres giros alcanzado | `{"error":{"code":"SPIN_LIMIT_REACHED","message":"No quedan giros disponibles","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #40

**Responsable: Viviana  |  POST /roulette/spins/{id}/accept**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /roulette/spins/{id}/accept |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Realiza giro o acepta resultado validado de la ruleta. |
| **URL completa** | https://[dominio]/api/v1/roulette/spins/{id}/accept |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {event_id:UUID, occurred_at:instant}. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{ack:Ack,spin:Spin,reward_decision:RewardDecision,intervention:Intervention}}. La aceptación idempotente siempre devuelve la decisión original; no crea un giro adicional. |
| **Reglas y validaciones** | Aceptar solo el último Spin propio, válido y no descartado. ACTIVITY: accepted=true, intervención PAUSE_ACCEPTED y posterior POST /pauses con spin_id, sin concesión de tiempo. TIME_PRIZE: validar la elegibilidad, incluido el estado abierto de la intervención, verificar el máximo diario compartido y conceder atómicamente +5 o +10 minutos (tercer giro), registrando RewardDecision de source=RULETA. El número de aplazamientos queda fuera de los criterios de inelegibilidad y aceptar el premio conserva el contador. Si granted=true, Intervention.state=PRIZE_ACCEPTED; al pasar de POSTPONED a PAUSE_ACCEPTED o PRIZE_ACCEPTED se limpia `resume_at` en la misma transacción (A.4). En todos los resultados registrar en intervention.reward_decisions la misma decisión devuelta en reward_decision. Reintentos por event_id y concurrencia sobre usuario+spin_id no duplican minutos. Si no hay cupo: granted=false, reason=DAILY_CAP, se conservan el estado y `resume_at`, no se concede tiempo y sigue disponible elegir pausa. Requiere conexión y backend. |
| **Trazabilidad SRS** | Trazabilidad: RF-07, RF-16, RF-22, RF-23 y RF-38. La SRS 2.3 AUTORIZA expresamente extensiones controladas mediante (a) pausa calificable completada +5 minutos si la opción está habilitada y (b) premio raro de ruleta +5 minutos, o +10 en tercer giro. Ambos orígenes comparten el mismo máximo diario. Se elimina la supuesta contradicción D31. El backend no acepta minutos arbitrarios enviados por Android. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Giro aceptado y decisión validada | `{"data":{"ack":{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","received_at":"2026-10-09T15:00:00Z"},"spin":{"id":"33333333-3333-4333-8333-333333333333","intervention_id":"22222222-2222-4222-8222-222222222222","index":3,"multiplier":2,"outcome":"TIME_PRIZE","pause_type":null,"minutes":10,"occurred_at":"2026-10-09T15:00:00Z","validated_at":"2026-10-09T15:00:00Z","accepted":true,"prize_probability":0.02},"reward_decision":{"granted":true,"reason":"GRANTED","reward":{"id":"77777777-7777-4777-8777-777777777777","source":"RULETA","source_id":"33333333-3333-4333-8333-333333333333","logical_day":"2026-10-09","minutes":10,"granted_at":"2026-10-09T15:00:00Z"}},"intervention":{"id":"22222222-2222-4222-8222-222222222222","usage_event_id":"11111111-1111-4111-8111-111111111111","app_package":"com.app.ejemplo","matched_rule_ids":["22222222-2222-4222-8222-222222222222"],"daily_limit_triggered":true,"requested_level":"SUAVE","applied_level":"SUAVE","state":"PRIZE_ACCEPTED","postponements":2,"resume_at":null,"limited_until":null,"created_at":"2026-10-09T15:00:00Z","reward_decisions":[{"granted":true,"reason":"GRANTED","reward":{"id":"77777777-7777-4777-8777-777777777777","source":"RULETA","source_id":"33333333-3333-4333-8333-333333333333","logical_day":"2026-10-09","minutes":10,"granted_at":"2026-10-09T15:00:00Z"}}]}}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #41

**Responsable: Valentina  |  GET /metrics**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /metrics |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta métricas de bienestar digital por periodo. |
| **URL completa** | https://[dominio]/api/v1/metrics |
| **Parámetros de entrada** | Query: ?from=`<instant>`&to=`<instant>`&group_by=DAY\|APP opcional; rango obligatorio. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{summary:Metrics, groups:[{logical_day?:date, app_package?:string, metrics:Metrics}]}}. |
| **Reglas y validaciones** | Consulta métricas del usuario autenticado en [from,to), con rango máximo de 180 días y sin sumar eventos pendientes de sincronización. Las extensiones incluyen únicamente concesiones confirmadas PAUSA_ACTIVA o RULETA; los grupos por app no incluyen pausas voluntarias sin app asociada. |
| **Trazabilidad SRS** | Trazabilidad: RF-29 a RF-32, RNF-08, RNF-09 y RNF-15. Las métricas se consultan por usuario autenticado; los indicadores del piloto deberán discriminar fecha lógica y aplicación. Un canal agregado o de investigación no forma parte de estos endpoints personales. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"summary":{"period":{"from":"2026-10-01T03:00:00Z","to":"2026-10-08T03:00:00Z","time_zone":"America/Santiago"},"screen_seconds":27000,"openings":22,"movement_minutes":35,"pauses_proposed":8,"pauses_completed":6,"extensions":{"count":1,"minutes":5,"by_source":[{"source":"PAUSA_ACTIVA","count":1,"minutes":5}]},"coverage":"COMPLETE","calculated_at":"2026-10-09T15:00:00Z"},"groups":[]}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_QUERY","message":"Los parámetros de consulta no son válidos","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #42

**Responsable: Valentina  |  GET /metrics/weekly-summary**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /metrics/weekly-summary |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Entrega resumen comparativo semanal. |
| **URL completa** | https://[dominio]/api/v1/metrics/weekly-summary |
| **Parámetros de entrada** | Query: ?week_start=`<date>`; fecha local de lunes (D20). |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{period:Period, average_daily_seconds:number, days:[{day:Day, screen_seconds:integer, movement_minutes:number, coverage:string}], previous_week_average_daily_seconds:integer\|null, change_percent:number\|null, reason:string\|null}}. |
| **Reglas y validaciones** | week_start es fecha local del lunes de inicio; devolver exactamente siete días lógicos completos de lunes a domingo, intervalo [from,to) hasta el lunes siguiente. days contiene un elemento por cada día del período y ninguno fuera. change_percent=(promedio_actual−promedio_previo)/promedio_previo×100; base ausente o cero produce null con reason=NO_BASELINE o BASELINE_ZERO. |
| **Trazabilidad SRS** | Trazabilidad: RF-29 a RF-32, RNF-08, RNF-09 y RNF-15. Las métricas se consultan por usuario autenticado; los indicadores del piloto deberán discriminar fecha lógica y aplicación. Un canal agregado o de investigación no forma parte de estos endpoints personales. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"period":{"from":"2026-10-05T03:00:00Z","to":"2026-10-12T03:00:00Z","time_zone":"America/Santiago"},"average_daily_seconds":3900,"days":[{"day":{"logical_day":"2026-10-05","starts_at":"2026-10-05T03:00:00Z","ends_at":"2026-10-06T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"},"screen_seconds":3600,"movement_minutes":3,"coverage":"COMPLETE"},{"day":{"logical_day":"2026-10-06","starts_at":"2026-10-06T03:00:00Z","ends_at":"2026-10-07T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"},"screen_seconds":3700,"movement_minutes":4,"coverage":"COMPLETE"},{"day":{"logical_day":"2026-10-07","starts_at":"2026-10-07T03:00:00Z","ends_at":"2026-10-08T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"},"screen_seconds":3800,"movement_minutes":5,"coverage":"COMPLETE"},{"day":{"logical_day":"2026-10-08","starts_at":"2026-10-08T03:00:00Z","ends_at":"2026-10-09T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"},"screen_seconds":3900,"movement_minutes":6,"coverage":"COMPLETE"},{"day":{"logical_day":"2026-10-09","starts_at":"2026-10-09T03:00:00Z","ends_at":"2026-10-10T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"},"screen_seconds":4000,"movement_minutes":7,"coverage":"COMPLETE"},{"day":{"logical_day":"2026-10-10","starts_at":"2026-10-10T03:00:00Z","ends_at":"2026-10-11T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"},"screen_seconds":4100,"movement_minutes":8,"coverage":"COMPLETE"},{"day":{"logical_day":"2026-10-11","starts_at":"2026-10-11T03:00:00Z","ends_at":"2026-10-12T03:00:00Z","time_zone":"America/Santiago","reset_time":"00:00"},"screen_seconds":4200,"movement_minutes":9,"coverage":"COMPLETE"}],"change_percent":-7.14,"reason":null,"previous_week_average_daily_seconds":4200}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_QUERY","message":"Los parámetros de consulta no son válidos","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #43

**Responsable: Valentina  |  GET /metrics/pilot-indicators**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /metrics/pilot-indicators |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Indicadores individuales del piloto por aplicación y día. |
| **URL completa** | https://[dominio]/api/v1/metrics/pilot-indicators |
| **Parámetros de entrada** | Query: ?from=`<instant>`&to=`<instant>`. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{period:Period, by_app:[{app_package:string, days:[{logical_day:date, usage_seconds:integer, openings:integer, coverage:COMPLETE\|PARTIAL\|UNKNOWN}], mean_session_seconds:number\|null}], adherence_rate:number\|null, ignored:integer, cancelled:integer, postponements:integer, temporary_limits:integer, roulette_spins:integer, extensions:ExtensionMetrics, retention_2_weeks:boolean\|null, retention_4_weeks:boolean\|null, coverage:COMPLETE\|PARTIAL\|UNKNOWN}}. Desglosar por día lógico y aplicación satisface explícitamente «minutos diarios por app» de RF-32; la visualización transforma usage_seconds/60 a minutos. |
| **Reglas y validaciones** | Los indicadores son individuales, por usuario autenticado, en el intervalo semiabierto [from,to). Todo elemento by_app.days debe pertenecer al período consultado y cada día lógico debe relacionarse con la zona horaria efectiva. No confundir datos pendientes del cliente con ceros; sin denominador de adherencia devolver null. El tratamiento agregado del piloto exige un proceso interno autorizado, no este endpoint personal. |
| **Trazabilidad SRS** | Trazabilidad: RF-29 a RF-32, RNF-08, RNF-09 y RNF-15. Las métricas se consultan por usuario autenticado; los indicadores del piloto deberán discriminar fecha lógica y aplicación. Un canal agregado o de investigación no forma parte de estos endpoints personales. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"period":{"from":"2026-10-05T03:00:00Z","to":"2026-10-12T03:00:00Z","time_zone":"America/Santiago"},"by_app":[{"app_package":"com.app.ejemplo","days":[{"logical_day":"2026-10-09","usage_seconds":1800,"openings":1,"coverage":"COMPLETE"}],"mean_session_seconds":1800}],"adherence_rate":75,"ignored":0,"cancelled":0,"postponements":1,"temporary_limits":0,"roulette_spins":2,"extensions":{"count":1,"minutes":5,"by_source":[{"source":"PAUSA_ACTIVA","count":1,"minutes":5}]},"retention_2_weeks":null,"retention_4_weeks":null,"coverage":"COMPLETE"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_QUERY","message":"Los parámetros de consulta no son válidos","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #44

**Responsable: Andrés  |  GET /gamification/progress**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /gamification/progress |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta rachas, desafíos y trofeos; sin XP. |
| **URL completa** | https://[dominio]/api/v1/gamification/progress |
| **Parámetros de entrada** | No tiene parámetros de ruta ni de consulta. Método GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{current_streak_days:integer, best_streak_days:integer, forgiveness_available:boolean, consecutive_compliant_days_since_forgiveness:integer, active_challenge:Challenge\|null, trophies_unlocked:integer, calculated_at:instant}}. No se devuelve xp_total; RF-37 solo exige progreso de rachas, desafíos y trofeos. |
| **Reglas y validaciones** | Cumple día si uso<=límite efectivo y, cuando recibió intervención, completó al menos una pausa propuesta. Sin intervención basta cumplir límite. Una extensión válida no rompe racha. |
| **Trazabilidad SRS** | Trazabilidad: RF-33 a RF-38. El backend calcula rachas, perdón, desafíos y trofeos a partir de eventos confirmados; no existe XP en la SRS 2.3. Solo RF-38 autoriza +5 por pausa calificable o +5/+10 por ruleta bajo el máximo compartido; ninguna ruta pública permite escribir progreso ni minutos arbitrarios. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"current_streak_days":7,"best_streak_days":7,"forgiveness_available":true,"consecutive_compliant_days_since_forgiveness":7,"active_challenge":{"id":"33333333-3333-4333-8333-333333333333","code":"HIDRA_SCROLL","name":"La Hidra del Scroll","condition":"3 impulsos superados","period":{"from":"2026-10-01T03:00:00Z","to":"2026-10-08T03:00:00Z","time_zone":"America/Santiago"},"progress":{"current":2,"target":3,"details":{}},"completed":false,"completed_at":null},"trophies_unlocked":2,"calculated_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #45

**Responsable: Andrés  |  GET /gamification/challenges**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /gamification/challenges |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Lista desafíos semanales y sus avances. |
| **URL completa** | https://[dominio]/api/v1/gamification/challenges |
| **Parámetros de entrada** | Query opcional: week_start?:date (lunes local), limit?:integer (1..100), cursor?:string. GET paginado y sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 lista de Challenge. Challenge = {id:UUID, code:string, name:string, condition:string, period:Period, progress:{current:integer, target:integer, details:object}, completed:boolean, completed_at:instant\|null}. |
| **Reglas y validaciones** | Un solo desafío semanal activo; evitar repetir el anterior cuando sea posible. Selección determinística por usuario y semana, guardada para que las consultas no la cambien. |
| **Trazabilidad SRS** | Trazabilidad: RF-33 a RF-38. El backend calcula rachas, perdón, desafíos y trofeos a partir de eventos confirmados; no existe XP en la SRS 2.3. Solo RF-38 autoriza +5 por pausa calificable o +5/+10 por ruleta bajo el máximo compartido; ninguna ruta pública permite escribir progreso ni minutos arbitrarios. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":[{"id":"33333333-3333-4333-8333-333333333333","code":"HIDRA_SCROLL","name":"La Hidra del Scroll","condition":"Superar 3 impulsos de uso durante la semana, uno en la mañana, uno en la tarde y uno en la noche. Un impulso se supera al completar una pausa vinculada a la intervención.","period":{"from":"2026-10-05T03:00:00Z","to":"2026-10-12T03:00:00Z","time_zone":"America/Santiago"},"progress":{"current":2,"target":3,"details":{"manana":true,"tarde":true,"noche":false,"historial_incompleto":false}},"completed":false,"completed_at":null}],"pagination":{"next_cursor":null,"has_more":false}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_CURSOR","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #46

**Responsable: Camilo  |  GET /gamification/trophies**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /gamification/trophies |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Lista trofeos y condiciones visibles o secretas. |
| **URL completa** | https://[dominio]/api/v1/gamification/trophies |
| **Parámetros de entrada** | Query opcional: unlocked?:boolean, limit?:integer (1..100), cursor?:string. GET paginado y sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 lista de Trophy. Trophy = {id:UUID, name:string\|null, rarity:COMUN\|RARO\|EPICO\|SECRETO, secret:boolean, condition:string\|null, progress:{current:integer, target:integer}\|null, unlocked:boolean, unlocked_at:instant\|null}. |
| **Reglas y validaciones** | Para secreto bloqueado: name, condition y progress=null; usar id opaco sin código que revele su condición. Tras desbloqueo, mostrar sus valores. Nunca recompensa tiempo por desafíos ni trofeos. |
| **Trazabilidad SRS** | Trazabilidad: RF-33 a RF-38. El backend calcula rachas, perdón, desafíos y trofeos a partir de eventos confirmados; no existe XP en la SRS 2.3. Solo RF-38 autoriza +5 por pausa calificable o +5/+10 por ruleta bajo el máximo compartido; ninguna ruta pública permite escribir progreso ni minutos arbitrarios. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":[{"id":"33333333-3333-4333-8333-333333333333","name":"Primer Paso","rarity":"COMUN","secret":false,"condition":"Primera pausa","progress":{"current":1,"target":1},"unlocked":true,"unlocked_at":"2026-10-09T15:00:00Z"}],"pagination":{"next_cursor":null,"has_more":false}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_CURSOR","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #47

**Responsable: Valentina  |  GET /privacy/notices**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /privacy/notices |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta términos y avisos antes del registro. |
| **URL completa** | https://[dominio]/api/v1/privacy/notices |
| **Parámetros de entrada** | No tiene parámetros de ruta ni de consulta. Método GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | No requiere Bearer; validaciones de acceso público. |
| **Respuesta / esquema** | 200 {data:{terms:{version:string, text:string}, purposes:[{code:string, version:string, text:string, optional:boolean, data_types:string[], duration:string, third_party_disclosure:string\|null}]}}. |
| **Reglas y validaciones** | Informar finalidad, duración y datos antes de activación. Aceptar términos no equivale a consentir finalidades opcionales ni a otorgar permisos Android. |
| **Trazabilidad SRS** | Trazabilidad: RNF-01, RNF-02, RNF-05, RNF-06, RNF-07, RNF-14, RNF-16, RNF-17, RNF-19 y OTR-01 a OTR-09. Los derechos de acceso, rectificación, supresión, oposición y portabilidad, y la separación de términos, permisos y consentimiento, son exigencias vigentes del SRS. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"terms":{"version":"1.0","text":"Condiciones de uso"},"purposes":[{"code":"LOCATION","version":"1","text":"Activación opcional de contextos","optional":true,"data_types":["coordenadas de contexto"],"duration":"Hasta eliminar contexto","third_party_disclosure":null}]}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #48

**Responsable: Andrés  |  GET /me/consents**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/consents |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta consentimientos vigentes. |
| **URL completa** | https://[dominio]/api/v1/me/consents |
| **Parámetros de entrada** | No tiene parámetros de ruta ni de consulta. Método GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:ConsentState[]}. Esta operación GET devuelve exclusivamente estados vigentes de consentimiento; no crea eventos ni devuelve Ack. |
| **Reglas y validaciones** | Versión y finalidad conocidas. Guardar versión, fecha, hora y estado; revocación desactiva función dependiente. El cliente aplica revocación local inmediata y sincroniza después. Permisos Android se comprueban en dispositivo, no se conceden por esta API. |
| **Trazabilidad SRS** | Trazabilidad: RNF-01, RNF-02, RNF-05, RNF-06, RNF-07, RNF-14, RNF-16, RNF-17, RNF-19 y OTR-01 a OTR-09. Los derechos de acceso, rectificación, supresión, oposición y portabilidad, y la separación de términos, permisos y consentimiento, son exigencias vigentes del SRS. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":[{"purpose_code":"LOCATION","text_version":"1","state":"GRANTED","occurred_at":"2026-10-09T15:00:00Z"}]}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #49

**Responsable: Andrés  |  POST /me/consents/events**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/consents/events |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Registra revocación o concesión de consentimiento. |
| **URL completa** | https://[dominio]/api/v1/me/consents/events |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {event_id:UUID,occurred_at:instant,purpose_code:string,text_version:string,state:GRANTED\|REVOKED}. Todos los campos obligatorios; idempotencia por event_id. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{ack:Ack,effective_state:GRANTED\|REVOKED}}. No incluye la respuesta de consulta GET #48. |
| **Reglas y validaciones** | Versión y finalidad conocidas. Guardar versión, fecha, hora y estado; revocación desactiva función dependiente. El cliente aplica revocación local inmediata y sincroniza después. Permisos Android se comprueban en dispositivo, no se conceden por esta API. |
| **Trazabilidad SRS** | Trazabilidad: RNF-01, RNF-02, RNF-05, RNF-06, RNF-07, RNF-14, RNF-16, RNF-17, RNF-19 y OTR-01 a OTR-09. Los derechos de acceso, rectificación, supresión, oposición y portabilidad, y la separación de términos, permisos y consentimiento, son exigencias vigentes del SRS. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"ack":{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","received_at":"2026-10-09T15:00:00Z"},"effective_state":"GRANTED"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Conflicto de operación | `{"error":{"code":"INVALID_STATE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #50

**Responsable: Valentina  |  POST /me/privacy-requests**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/privacy-requests |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Tramita solicitudes de derechos personales. |
| **URL completa** | https://[dominio]/api/v1/me/privacy-requests |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | POST {operation_id:UUID, type:ACCESS\|RECTIFICATION\|ERASURE\|OBJECTION\|PORTABILITY, details?:string, changes?:{email?:string, name?:string}}. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 202 {data:PrivacyRequest}. La solicitud se tramita de forma asíncrona, identificada por operation_id. |
| **Reglas y validaciones** | D22 propone tramitación asíncrona y enlaces de exportación temporales autorizados. Validar campos según tipo; rectificar correo requiere verificar el nuevo correo. Solicitudes de supresión revocan sesiones al aceptarse; notificación de término por canal previamente verificado. |
| **Trazabilidad SRS** | Trazabilidad: RNF-01, RNF-02, RNF-05, RNF-06, RNF-07, RNF-14, RNF-16, RNF-17, RNF-19 y OTR-01 a OTR-09. Los derechos de acceso, rectificación, supresión, oposición y portabilidad, y la separación de términos, permisos y consentimiento, son exigencias vigentes del SRS. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **202** | Respuesta exitosa conforme al esquema | `{"data":{"id":"33333333-3333-4333-8333-333333333333","type":"ACCESS","status":"RECEIVED","requested_at":"2026-10-09T15:00:00Z","completed_at":null,"result":null}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Conflicto de operación | `{"error":{"code":"INVALID_STATE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #51

**Responsable: Valentina  |  GET /me/privacy-requests/{id}**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /me/privacy-requests/{id} |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Consulta el estado de una solicitud de privacidad propia. |
| **URL completa** | https://[dominio]/api/v1/me/privacy-requests/{id} |
| **Parámetros de entrada** | id (path, UUID obligatorio de solicitud propia). GET sin cuerpo, sin parámetros POST ni filtros. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:PrivacyRequest}. Devuelve únicamente la solicitud identificada por id; no inicia una nueva solicitud. |
| **Reglas y validaciones** | Solo el titular puede consultar su solicitud. No se permiten cambios ni creación en GET; si no existe o no pertenece al titular, 404 RESOURCE_NOT_FOUND. El enlace de exportación, si existe, es temporal y autorizado. |
| **Trazabilidad SRS** | Trazabilidad: RNF-01, RNF-02, RNF-05, RNF-06, RNF-07, RNF-14, RNF-16, RNF-17, RNF-19 y OTR-01 a OTR-09. Los derechos de acceso, rectificación, supresión, oposición y portabilidad, y la separación de términos, permisos y consentimiento, son exigencias vigentes del SRS. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Consulta de solicitud completada | `{"data":{"id":"33333333-3333-4333-8333-333333333333","type":"ACCESS","status":"RECEIVED","requested_at":"2026-10-09T15:00:00Z","completed_at":null,"result":null}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #52

**Responsable: Camilo, Andrés, Viviana y Valentina  |  GET /health**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /health |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Comprueba salud del backend sin revelar secretos. |
| **URL completa** | https://[dominio]/health |
| **Parámetros de entrada** | No tiene parámetros de ruta ni de consulta. Método GET sin cuerpo. |
| **Cabeceras requeridas** | Accept: application/json |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | No requiere Bearer; validaciones de acceso público. |
| **Respuesta / esquema** | 200 {data:{status:"ok"}}; 503 {data:{status:"unavailable"}}. |
| **Reglas y validaciones** | GET de disponibilidad público sin Bearer y sin parámetros. 200 cuando el backend y sus dependencias esenciales están operativos; 503 cuando la comprobación falla, con cuerpo mínimo. No exponer topología, secretos ni datos personales. Registrar observabilidad estructurada sin tokens ni imágenes. |
| **Trazabilidad SRS** | Trazabilidad: RNF-01, RNF-02, RNF-05, RNF-06, RNF-07, RNF-14, RNF-16, RNF-17, RNF-19 y OTR-01 a OTR-09. Los derechos de acceso, rectificación, supresión, oposición y portabilidad, y la separación de términos, permisos y consentimiento, son exigencias vigentes del SRS. |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"status":"ok"}}` |
| **503** | Servicio temporalmente no disponible | `{"data":{"status":"unavailable"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #53

**Responsable: Camilo |  POST /usage-coverage/events**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /usage-coverage/events |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Informa intervalos de monitoreo verificables. |
| **URL completa** | https://[dominio]/api/v1/usage-coverage/events |
| **Parámetros de entrada** | Sin parámetros de ruta; los campos del body figuran abajo. |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {event_id:UUID, occurred_at:instant, interval_start:instant, interval_end:instant, app_package:string, monitoring:AVAILABLE\|UNAVAILABLE, reason?:string, config_version:integer} |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Ack} |
| **Reglas y validaciones** | Intervalos de cobertura con UUID estable e idempotencia por event_id. UNKNOWN no significa cero segundos de uso; los datos pendientes offline permanecen en la cola hasta recibir Ack. Validar interval_start<interval_end. |
| **Trazabilidad SRS** | RF-10/RF-17/RF-32 · RNF-09 · D28 |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","received_at":"2026-10-09T15:00:00Z"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **409** | Conflicto de operación | `{"error":{"code":"INVALID_STATE","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #54

**Responsable: Camilo  |  POST /interventions/{id}/delivery-events**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /interventions/{id}/delivery-events |
| **Versión de la API** | v1 |
| **Método HTTP** | POST |
| **Descripción** | Confirma presentación o fallo de una intervención. |
| **URL completa** | https://[dominio]/api/v1/interventions/{id}/delivery-events |
| **Parámetros de entrada** | id (path, obligatorio, UUID del recurso propio) |
| **Cabeceras requeridas** | Accept: application/json; Content-Type: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | {event_id:UUID, occurred_at:instant, channel:NOTIFICATION\|OVERLAY\|ACCESS_LIMITATION, outcome:PRESENTED\|FAILED\|UNKNOWN, requested_level:Level, applied_level:Level, reason?:string} |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:{ack:Ack, intervention_id:UUID, last_delivery_outcome:string}} |
| **Reglas y validaciones** | El evento puede observarse offline y enviarse posteriormente, conservando event_id y occurred_at; el cliente debe reconciliar primero intervention_id de #25. PRESENTED requiere evidencia, y la degradación por permisos se informa como FAILED/UNKNOWN sin falsear éxito. |
| **Trazabilidad SRS** | RF-03/RF-14/RF-16 · RNF-19 · D30 |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":{"ack":{"event_id":"11111111-1111-4111-8111-111111111111","status":"ACCEPTED","received_at":"2026-10-09T15:00:00Z"},"intervention_id":"22222222-2222-4222-8222-222222222222","last_delivery_outcome":"PRESENTED"}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **404** | Recurso no encontrado | `{"error":{"code":"RESOURCE_NOT_FOUND","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

## Contrato #55

**Responsable: Camilo|  GET /pauses**

| Sección | Descripción / Detalle |
| :---- | :---- |
| **Ruta del Endpoint** | /pauses |
| **Versión de la API** | v1 |
| **Método HTTP** | GET |
| **Descripción** | Inicia o lista pausas activas según método. |
| **URL completa** | https://[dominio]/api/v1/pauses |
| **Parámetros de entrada** | Query: from:instant y to:instant obligatorios; state?:State, limit?:integer y cursor?:string opcionales. Intervalo [from,to), con paginación. |
| **Cabeceras requeridas** | Accept: application/json; Authorization: Bearer `<access_token>` |
| **Cuerpo de solicitud** | No aplica. |
| **Autenticación** | Sí. Authorization: Bearer `<access_token>` del propietario. |
| **Respuesta / esquema** | 200 {data:Pause[],pagination:{next_cursor:string\|null,has_more:boolean}} |
| **Reglas y validaciones** | Historial paginado por propietario, ordenado por started_at/id; sin vídeo ni landmarks (D32). |
| **Trazabilidad SRS** | RF-26 · OTR-04 · D32 |

### Respuestas HTTP y ejemplos JSON

| Código HTTP | Descripción | Ejemplo de respuesta JSON |
| :---- | :---- | :---- |
| **200** | Respuesta exitosa conforme al esquema | `{"data":[{"id":"33333333-3333-4333-8333-333333333333","intervention_id":"22222222-2222-4222-8222-222222222222","origin":"INTERVENTION","exercise_id":"33333333-3333-4333-8333-333333333333","pause_type":"ESTIRAMIENTO_RAPIDO","context_id":null,"state":"STARTED","started_at":"2026-10-09T15:00:00Z","effective_configuration":{"sets":1,"repetitions":5,"active_seconds":null,"rest_seconds":0,"estimated_duration_seconds":20},"estimated_duration_seconds":20}],"pagination":{"next_cursor":null,"has_more":false}}` |
| **401** | Sesión ausente, inválida o caducada | `{"error":{"code":"UNAUTHENTICATED","message":"No autenticado","details":[],"request_id":"req_ejemplo"}}` |
| **400** | Parámetros o filtros inválidos | `{"error":{"code":"INVALID_CURSOR","message":"No se puede completar la operación","details":[],"request_id":"req_ejemplo"}}` |
| **422** | Validación de los campos de entrada | `{"error":{"code":"VALIDATION_ERROR","message":"Revise los campos indicados","details":[],"request_id":"req_ejemplo"}}` |
| **500** | Fallo interno inesperado | `{"error":{"code":"INTERNAL_ERROR","message":"Error interno del servidor","details":[],"request_id":"req_ejemplo"}}` |

# ANEXO A — CATÁLOGO NORMATIVO DE MODELOS Y REGLAS DE TRANSPORTE (API v1.6)

Aplicabilidad: los 55 contratos vigentes (revisión correctiva de consistencia de API v1.6). Este anexo define la semántica contractual de los campos usados por las fichas. Ante conflicto entre un ejemplo y este catálogo, se corrige el ejemplo; ante conflicto con SRS MoveOut 2.3, prevalece el SRS. Los nombres nuevos de campos son decisiones de diseño del contrato, no requisitos adicionales atribuidos al SRS.

Convención formal: campo:T es obligatorio; campo?:T es opcional; T|null admite null explícito. Campos no especificados se rechazan con 422 VALIDATION_ERROR, excepto extensiones futuras versionadas explícitamente. Fechas y marcas horarias siempre son instantes UTC ISO-8601 con Z; UUID es un identificador RFC 4122 estable; boolean no admite números o cadenas.

## A.1 Tipos primitivos y envoltorios

UUID: cadena de 36 caracteres con formato 8-4-4-4-12; la reutilización del identificador con un contenido incompatible devuelve 409 IDEMPOTENCY_CONFLICT. instant: ISO-8601 UTC (p. ej., 2026-10-09T15:00:00Z). date: YYYY-MM-DD en día lógico local. time: HH:mm (24 horas). zone: identificador IANA existente; PackageName: identificador de paquete Android no vacío; integer: entero sin decimales; number: número finito. Listas [] no equivalen a null.

Success`<T>` = {data:T} (obligatorio). ListSuccess`<T>` = {data:T[], pagination:Pagination}. Pagination = {next_cursor:string|null,has_more:boolean}. Si has_more=false, next_cursor=null; el cursor es opaco y solo se utiliza en endpoints que lo declaran. ErrorResponse = {error:{code:string,message:string,details:object[],request_id:string}}; el código HTTP coincide con la tabla de cada operación. Un 204 no contiene cuerpo, ni siquiera JSON vacío. El cliente no debe interpretar una respuesta HTTP 200 como aceptación de un efecto no persistido.

## A.2 Cuenta, sesión y configuración

Account = {id:UUID,email:string,name:string|null,created_at:instant}. email obligatorio, normalizado y validado; name anulable en alta. TokenPair = {access_token:string,token_type:'Bearer',expires_in:integer,refresh_token:string,refresh_expires_at:instant}; expires_in entre 1 y 900 segundos y refresh con vigencia máxima de 30 días, rotación y revocación conforme RNF-07. Nunca registrar tokens ni contraseñas en logs. RegisterInput = {email:string,password:string,password_confirmation:string,terms_version:string,terms_accepted:true,adult_confirmed:true}. Seis campos obligatorios en POST /auth/register. Contraseñas iguales, sin guardar confirmación; terms_version igual a la publicada por GET /privacy/notices y aceptación de términos persistida con versión y timestamp en servidor. adult_confirmed=true es una autodeclaración de tener al menos 18 años, no verificación de identidad. Falta de confirmación adulta: 422 AGE_REQUIREMENT; confirmación de contraseña o términos incorrectos: 422 VALIDATION_ERROR. Términos y consentimientos opcionales son decisiones distintas.

ProgressSummary = {streak_days:integer,challenge_completed:boolean,trophies_unlocked:integer}; contadores no negativos. Profile = Account + {version:integer,updated_at:instant,intervention_level:Level,gamification:ProgressSummary}. Level = SUAVE|INSISTENCIA|LIMITACION. PATCH /me solo admite {name?:string}; si aparece name, longitud de 1 a 100 caracteres una vez recortado, no se aceptan campos de progreso.

UserSettings = {intervention_level:Level,time_zone:zone,version:integer,updated_at:instant,pending:{time_zone:zone,effective_from:instant}|null}. La versión se incrementa al modificar el recurso; pending no sustituye la configuración actualmente efectiva. Cambiar la zona no regenera concesiones pasadas.

DailyLimitInput = {app_packages:PackageName[],base_minutes:integer,reset_time:time,active_break_extensions_enabled:boolean,max_daily_extensions:integer}; los cinco campos son obligatorios en PUT; paquetes únicos y al menos uno, base_minutes>0, max_daily_extensions>=0. DailyLimit = DailyLimitInput + {version:integer,updated_at:instant,pending:{configuration:DailyLimitInput,effective_from:instant}|null}. max_daily_extensions mide CONCESIONES, no minutos: +5 y +10 consumen una cada una.

Day = {logical_day:date,starts_at:instant,ends_at:instant,time_zone:zone,reset_time:time}, con starts_at<ends_at y fechas calculadas según RNF-15. RulesState = {day:Day,base_minutes:integer,extra_minutes:integer,effective_minutes:integer,used_seconds:integer,remaining_seconds:integer,extension_count:integer,max_daily_extensions:integer,compliant_days:integer,rules:Rule[]}; todos los contadores no negativos. effective_minutes=base_minutes+extra_minutes y remaining_seconds=max(0,effective_minutes*60-used_seconds). extra_minutes/extension_count incluyen solo concesiones confirmadas por backend.

## A.3 Contextos y reglas

Location = {latitude:number,longitude:number,radius_meters:number}; latitude entre -90 y 90, longitude entre -180 y 180, radius_meters>0. ContextInput = {name:string,icon:string,location:Location|null,auto_activation:boolean,allowed_activity_types:string[]}; propiedades obligatorias en POST, nombre/icono no vacíos y tipos únicos y no vacíos. Si auto_activation=true, location no puede ser null y se requiere consentimiento vigente y permiso Android. Context = ContextInput + {id:UUID,version:integer,updated_at:instant}. PATCH acepta un subconjunto no vacío de ContextInput; DELETE no acepta cuerpo.

RuleType = LONG_SESSION|FREQUENT_USE. RuleInput = {type:RuleType,app_packages:PackageName[],enabled:boolean,max_minutes?:integer,rest_minutes?:integer,max_usage_minutes?:integer,window_minutes?:integer}. Campos comunes obligatorios en POST: type, app_packages no vacío y enabled. LONG_SESSION exige max_minutes>0, rest_minutes>=0. FREQUENT_USE exige max_usage_minutes>0 y window_minutes>0 (ambos minutos enteros). Para cada app se suman los segundos efectivos de uso comprendidos en la ventana móvil de window_minutes, incluyendo solo la porción solapada de cada sesión y sin duplicados; se dispara al alcanzar max_usage_minutes*60. max_openings no sustituye el tiempo utilizado y no forma parte de este tipo. No mezclar parámetros exclusivos de los dos tipos (422 VALIDATION_ERROR); PATCH valida estado resultante y transiciones completas. Rule = RuleInput + {id:UUID,version:integer,updated_at:instant}. Las reglas actúan por aplicación y las coincidencias originan una intervención con todos los matched_rule_ids (RF-06/RF-08).

ActiveContext = {context_id:UUID|null,source:MANUAL|LOCATION|null,occurred_at:instant|null}. ContextEvent = {event_id:UUID,occurred_at:instant,context_id:UUID|null,source:MANUAL|LOCATION}; todos obligatorios y sin coordenadas de localización en el evento. Consentimiento y permiso se revisan al activar por LOCATION.

## A.4 Eventos sincronizables, conciliación e intervenciones

UsageEvent = {event_id:UUID,occurred_at:instant,app_package:PackageName,session_started_at:instant,session_ended_at:instant,usage_seconds:integer,openings:integer,config_version:integer,local_intervention_id?:UUID}. Todos obligatorios salvo local_intervention_id. session_started_at<=session_ended_at<=occurred_at, usage_seconds>=0 y no mayor que la duración de sesión, openings>=0, config_version>=1. local_intervention_id identifica una intervención ya presentada offline por Android y NO autoriza crear otra notificación.

Ack = {event_id:UUID,status:ACCEPTED|DUPLICATE,received_at:instant}. Cada reintento conserva event_id; DUPLICATE refiere al efecto originalmente persistido. BatchResult = {event_id:UUID,status:ACCEPTED|DUPLICATE|REJECTED,ack:Ack|null,intervention_id:UUID|null,local_intervention_id:UUID|null,error:{code:string,field?:string}|null}; status=REJECTED implica error no nulo, los demás no; una fila por entrada y en el orden de solicitud. intervention_id y local_intervention_id forman mapeo de conciliación entre cliente y servidor, sin duplicar intervención.

InterventionState = PENDING|POSTPONED|PAUSE_ACCEPTED|PAUSE_COMPLETED|IGNORED|CANCELLED|LIMITED|PRIZE_ACCEPTED. Intervention = {id:UUID,usage_event_id:UUID,app_package:PackageName,matched_rule_ids:UUID[],daily_limit_triggered:boolean,requested_level:Level,applied_level:Level,state:InterventionState,postponements:integer,resume_at:instant|null,limited_until:instant|null,created_at:instant,reward_decisions:RewardDecision[]}; matched_rule_ids puede estar vacío únicamente cuando daily_limit_triggered sea true. Toda intervención debe originarse por al menos una regla activada, por el límite diario o por ambos. El límite diario puede disparar una intervención por sí solo, incluso cuando ninguna regla coincide. postponements entre 0 y 2. `resume_at` representa el instante de reanudación de un aplazamiento vigente. Toda transición a POSTPONED mantiene un `resume_at` válido. Al salir de POSTPONED, la misma escritura establece `resume_at` en null y conserva el contador y el historial de eventos. Solo un POSTPONE válido incrementa el contador. Las operaciones que conservan el estado mantienen `resume_at`, salvo un nuevo POSTPONE válido que fija la fecha del nuevo aplazamiento. Se usa el ID definitivo reconciliado en rutas dependientes. En /roulette/spins/{id}/accept, ACTIVITY pasa a PAUSE_ACCEPTED sin conceder minutos; TIME_PRIZE concedido pasa a PRIZE_ACCEPTED y deja una copia exacta de reward_decision en reward_decisions. DAILY_CAP no concede minutos ni impide seleccionar una pausa.

InterventionEvent = {event_id:UUID,occurred_at:instant,action:ACCEPT_PAUSE|POSTPONE|IGNORE|CANCEL|LIMIT_APP,applied_level?:Level}. Los dos primeros campos y action obligatorios; POSTPONE suma 300 segundos y no supera dos aplazamientos. DeliveryEvent = {event_id:UUID,occurred_at:instant,channel:NOTIFICATION|OVERLAY|ACCESS_LIMITATION,outcome:PRESENTED|FAILED|UNKNOWN,requested_level:Level,applied_level:Level,reason?:string}. Eventos de entrega sin evidencia no pueden declararse PRESENTED.

## A.5 Ejercicios, pausas y resultados

PauseType = ESTIRAMIENTO_RAPIDO|RESET_POSTURA|PAUSA_OCULAR|CAMINAR_UNOS_PASOS|BAJO_IMPACTO|EJERCICIOS_CORTOS. La elección manual acepta solo estos seis tipos; nunca TIME_PRIZE. Exercise = {id:UUID,name:string,category:string,pause_types:PauseType[],difficulty:integer,compatible_context_ids:UUID[],requires_camera:boolean,sets:integer,repetitions:integer|null,active_seconds:integer|null,seconds_per_rep_estimate:integer|null,rest_seconds:integer,steps:string[],safety:ExerciseSafety,estimated_duration_seconds:integer}. ExerciseSafety = {space_required:string,precautions:string[],stop_if:string[],alternative_exercise_id:UUID|null,reference:string,reviewed:boolean}. Duraciones/conteos no negativos; sin vídeo, fotogramas ni landmarks en API.

ExercisePreference = {exercise_id:UUID,sets:integer,active_seconds:integer|null,rest_seconds:integer,allowed_context_ids:UUID[],excluded:boolean,estimated_duration_seconds:integer,version:integer,updated_at:instant}. sets>0, rest_seconds>=0. EffectiveExerciseConfiguration = {sets:integer,repetitions:integer|null,active_seconds:integer|null,rest_seconds:integer,estimated_duration_seconds:integer}. ExerciseConstraints = {min_sets:integer,max_sets:integer,min_active_seconds:integer|null,max_active_seconds:integer|null,max_rest_seconds:integer}; min<=max cuando ambos existen.

PauseCreate = {operation_id:UUID,local_pause_id:UUID,occurred_at:instant,intervention_id?:UUID,context_id:UUID|null,pause_type?:PauseType,spin_id?:UUID,exercise_id?:UUID,verification_method:MANUAL|MEDIAPIPE,config_version:integer}. Todos los campos sin ? obligatorios; exactamente uno entre pause_type, spin_id, exercise_id. Pause = {id:UUID,local_pause_id?:UUID,intervention_id:UUID|null,origin:MANUAL|INTERVENTION,exercise_id:UUID,pause_type:PauseType,context_id:UUID|null,state:STARTED|COMPLETED|ABANDONED|CANCELLED,spin_id?:UUID,started_at:instant,effective_configuration:EffectiveExerciseConfiguration,estimated_duration_seconds:integer}. local_pause_id es la referencia durable previa a sincronizar, no sustituye el id del backend. Si PauseCreate contiene spin_id, debe representar Spin ACTIVITY aceptado y propio; el backend preserva spin_id y deriva multiplier desde index. En giro 3, estimated_duration_seconds y effective_configuration.estimated_duration_seconds valen exactamente 2 × duración base del ejercicio. Ajustar carga dentro de seguridad o responder 409 NO_COMPATIBLE_EXERCISE. El cliente no envía duration ni multiplier; sin spin_id el factor es 1.

PauseResult = {event_id:UUID,occurred_at:instant,method:MANUAL|MEDIAPIPE,outcome:COMPLETED|ABANDONED|CANCELLED|NO_DETECTION|TECHNICAL_ERROR,repetitions_counted:integer,sets_completed:integer,active_seconds:integer,activity_fulfilled:boolean}. Conteos no negativos; COMPLETED exige activity_fulfilled=true y el resultado debe ser coherente con la configuración congelada al iniciar la pausa. Adaptation = {observations:integer,compliance_rate:number|null,decision:INCREASE|MAINTAIN|DECREASE,reason:string}; 0<=compliance_rate<=1 cuando no es null.

## A.6 Ruleta y concesiones de tiempo — decisión oficial RF-22

El límite de dos aplazamientos de RF-13 restringe las acciones nuevas de #31. Con los dos aplazamientos agotados, una intervención abierta sigue admitiendo giros válidos según #39 y la aceptación de un premio raro elegible según #40. La aceptación conserva el contador de aplazamientos y el premio se contabiliza como extensión de tiempo (RF-22, RF-23 y RF-38).

Spin = {id:UUID,intervention_id:UUID,index:integer,multiplier:integer,outcome:ACTIVITY|TIME_PRIZE,pause_type:PauseType|null,minutes:integer|null,occurred_at:instant,validated_at:instant,accepted:boolean,prize_probability:number}. index=1..3; multiplier=2 solo cuando index=3; en los otros giros es 1. El premio raro TIME_PRIZE tiene probabilidad exacta y fija 6/300=0.02=2 %, y cada uno de los seis tipos de pausa ESTIRAMIENTO_RAPIDO, RESET_POSTURA, PAUSA_OCULAR, CAMINAR_UNOS_PASOS, BAJO_IMPACTO y EJERCICIOS_CORTOS tiene probabilidad exacta y fija 49/300=16⅓ %, totalizando 98 % para las seis pausas. La implementación puede obtenerlo a partir de un entero uniforme no sesgado del 1 al 300: 6 valores para TIME_PRIZE y 49 valores diferentes por cada tipo de pausa, sin redondear los pesos. La distribución se aplica sin cambios a cada nuevo giro de index 1, 2 o 3 y no es configurable sin nueva revisión documental. TIME_PRIZE exige pause_type=null y minutes=5 o 10 según índice; ACTIVITY exige pause_type no nulo y minutes=null. El valor prize_probability=0.02 describe una constante del contrato, no una probabilidad ajustable. No se sortean giros sin conectividad. Si outcome=ACTIVITY e index=3, aplicar multiplier=2 al tiempo efectivo de la Pause iniciada desde ese Spin aceptado (CAMINAR_UNOS_PASOS de 120 s pasa a 240 s), sin alterar la distribución de probabilidad. TIME_PRIZE únicamente cambia los minutos potenciales +5→+10, con una sola concesión.

RewardSource = PAUSA_ACTIVA|RULETA. Reward = {id:UUID,source:RewardSource,source_id:UUID,logical_day:date,minutes:integer,granted_at:instant}. minutes=5 para PAUSA_ACTIVA; para RULETA vale 5, o 10 cuando la ruleta obtuvo TIME_PRIZE en el tercer giro. RewardDecision = {granted:boolean,reason:GRANTED|DAILY_CAP|NOT_ELIGIBLE|DUPLICATE|PENDING_DEPENDENCY,reward:Reward|null}. Solo granted=true permite reward no nulo y sumar minutos. source_id identifica inequívocamente el resultado de pausa o Spin origen; una causa solo concede una recompensa. Ninguna decisión pendiente offline concede minutos.

Control transaccional: para cada usuario y día lógico, las extensiones PAUSA_ACTIVA y RULETA usan el mismo cupo de max_daily_extensions. Validar elegibilidad, unicidad (usuario, source, source_id), cap disponible y registrar la concesión en una transacción atómica; incluso +10 consume una unidad. Reintentos/concurrencia devuelven la decisión previamente persistida. Si se sincroniza después del reinicio del día, el evento queda atribuido al día lógico original sin transferir minutos al actual (RF-38, RNF-08, RNF-15).

## A.7 Métricas, gamificación, privacidad y observabilidad

Period = {from:instant,to:instant,time_zone:zone}, con from<to e intervalo [from,to). ExtensionMetrics = {count:integer,minutes:integer,by_source:{source:RewardSource,count:integer,minutes:integer}[]}; todos los contadores no negativos y consistentes con la suma por origen. Metrics = {period:Period,screen_seconds:integer,openings:integer,movement_minutes:number,pauses_proposed:integer,pauses_completed:integer,extensions:ExtensionMetrics,coverage:COMPLETE|PARTIAL|UNKNOWN,calculated_at:instant}. UNKNOWN no equivale a cero.

WeeklySummary = {period:Period,average_daily_seconds:number,days:{day:Day,screen_seconds:integer,movement_minutes:number,coverage:COMPLETE|PARTIAL|UNKNOWN}[],previous_week_average_daily_seconds:integer|null,change_percent:number|null,reason:string|null}; days debe contener los siete días de lunes a domingo del período, ninguno fuera de [from,to). PilotIndicators = {period:Period,by_app:{app_package:PackageName,days:{logical_day:date,usage_seconds:integer,openings:integer,coverage:COMPLETE|PARTIAL|UNKNOWN}[],mean_session_seconds:number|null}[],adherence_rate:number|null,ignored:integer,cancelled:integer,postponements:integer,temporary_limits:integer,roulette_spins:integer,extensions:ExtensionMetrics,retention_2_weeks:boolean|null,retention_4_weeks:boolean|null,coverage:COMPLETE|PARTIAL|UNKNOWN}; todos los days dentro del período.

Challenge = {id:UUID,code:string,name:string,condition:string,period:Period,progress:{current:integer,target:integer,details:object},completed:boolean,completed_at:instant|null}. Trophy = {id:UUID,name:string|null,rarity:COMUN|RARO|EPICO|SECRETO,secret:boolean,condition:string|null,progress:{current:integer,target:integer}|null,unlocked:boolean,unlocked_at:instant|null}. Los trofeos secretos bloqueados ocultan sus condiciones; no generan minutos de pantalla.

ConsentState = {purpose_code:string,text_version:string,state:GRANTED|REVOKED,occurred_at:instant}. ConsentEvent = {event_id:UUID,occurred_at:instant,purpose_code:string,text_version:string,state:GRANTED|REVOKED}. PrivacyRequest = {id:UUID,type:ACCESS|RECTIFICATION|ERASURE|OBJECTION|PORTABILITY,status:RECEIVED|PROCESSING|COMPLETED|NEEDS_INFORMATION,requested_at:instant,completed_at:instant|null,result:{download_url:string|null,expires_at:instant|null}|null}. Las revocaciones se aplican localmente de inmediato y se sincronizan con UUID estable; permisos Android no se otorgan mediante API.

UsageCoverageEvent = {event_id:UUID,occurred_at:instant,interval_start:instant,interval_end:instant,app_package:PackageName,monitoring:AVAILABLE|UNAVAILABLE,reason?:string,config_version:integer}. interval_start<interval_end. HealthResponse = {data:{status:'ok'|'unavailable'}}. GET /health es público, no devuelve credenciales ni información interna y utiliza 200/503 según disponibilidad.

## A.8 Protocolo offline, dependencias y validación

El cliente conserva una cola protegida y persistente, asociada al usuario y a una configuración local de versión conocida. Cada operación retiene operation_id o event_id estable, occurred_at original, referencia local del recurso, dependencias y estado PENDING|SYNCING|CONFIRMED|REJECTED. Orden causal de publicación: UsageEvent → reconciliación Intervention → InterventionEvent/DeliveryEvent → PauseCreate → PauseResult → RewardDecision confirmada. Los giros y premios de ruleta solo existen al validarse en backend; las pausas locales son posibles sin conexión con ejercicios cacheados. La expiración de credenciales detiene el envío, no borra la cola; al reautenticar se comprueba pertenencia del usuario.

Matriz mínima de pruebas de aceptación: (1) verificación exhaustiva del espacio equiprobable de 300 resultados (6 premios y 49 valores por cada uno de los seis tipos de pausa), más comprobación estadística de frecuencias en giros de prueba, sin confundir muestras pequeñas con proporciones exactas; (2) los tres giros conservan 2 % para premio y 49/300 para cada tipo, mientras x2 produce 10 min únicamente en el tercer giro; (3) repetir event_id no consume giro ni duplica intervención/recompensa; (4) concurrencia cuando queda una concesión solo confirma una; (5) desconexión, reinicio del cliente, cola persistente y conciliación por dependencias; (6) pausar offline sin minutos provisionales; (7) cambio de día con recompensa tardía; (8) semanas completas lunes-domingo y fechas en período; (9) sin 401 en #47/#52; (10) validación de ejemplos JSON, códigos HTTP y modelos de cada ficha. (11) registro exige confirmación de contraseña, versión aceptada de términos y declaración de mayoría de edad; (12) FREQUENT_USE se dispara por minutos de uso dentro de la ventana, no por aperturas; (13) Spin ACTIVITY del tercer giro genera Pause segura de duración 2× y reintento idempotente; (14) TIME_PRIZE concedido devuelve Intervention.state=PRIZE_ACCEPTED y reward_decisions igual a reward_decision.

Fin del catálogo normativo API v1.6.
