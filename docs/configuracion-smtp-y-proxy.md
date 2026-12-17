# Configuración de SMTP y límites compartidos en el proxy

Esta guía corresponde al backend MoveOut en Docker Compose. El repositorio configura SMTP y límites locales por proceso, pero aún no define un proxy de producción. La publicación usa HTTPS en el proxy y mantiene PostgreSQL y la API en una red privada.

## 1. Publicar la versión de Términos

La versión vigente del MVP es `2026-12-15`; el texto está en [Términos y Condiciones v1](terminos-condiciones-v1.md). La migración `0008` lo publica en `version_terminos` y `.env.example` configura `CURRENT_TERMS_VERSION=2026-12-15`. El registro solicita que cada persona acepte esa versión. Los campos pendientes del texto deben completarse antes de un lanzamiento público. Si la versión configurada no existe en la tabla, el registro falla con `500 TERMS_VERSION_UNAVAILABLE`.

Para publicar una versión futura:

1. Agrega una migración que inserte el texto aprobado en `version_terminos` con un identificador nuevo.
2. Configura `CURRENT_TERMS_VERSION` con ese identificador en el entorno de la API.
3. Recrea la API y confirma que el cliente presenta y envía ese mismo identificador como `terms_version`.
4. No edites una fila ya aceptada por usuarios.

La aceptación de Términos no reemplaza el aviso de privacidad ni concede permisos de Android o consentimientos opcionales.

### Base local con la antigua migración 0004 de términos

La rama de autenticación publicó antes los términos con el identificador `0004`. `develop` usa ese identificador para consentimientos y los términos pasan a `0008`. En una base que ya aplicó la antigua `0004`, respalda la base y confirma que `alembic_version` contiene `0004`, que existe `2026-12-15` en `version_terminos` y que `consentimiento.fecha_recepcion` todavía no existe. Solo en ese caso, con la API detenida y la base activa, marca `0003` y ejecuta las migraciones pendientes.

```powershell
docker compose run --rm --no-deps api alembic stamp 0003
docker compose run --rm --no-deps api alembic upgrade head
docker compose up -d api
```

Una base que ya tenga la `0004` de `develop` continúa desde su revisión actual. La migración `0008` conserva el texto existente si coincide.

## 2. SMTP

Docker Compose pasa las variables SMTP del entorno a la API. El ejemplo las mantiene comentadas para evitar activar el envío sin credenciales. Sin `SMTP_HOST` y `SMTP_FROM_EMAIL`, `POST /api/v1/auth/password/forgot` responde `503 EMAIL_DELIVERY_UNAVAILABLE`.

El backend envía correos salientes para restablecer contraseñas. No recibe ni procesa correo entrante. Para una demostración pequeña sin dominio propio se puede usar Gmail SMTP con una cuenta exclusiva del proyecto. Para envíos transaccionales con dominio propio también se puede usar Brevo. No se necesita ejecutar un servidor SMTP en Docker ni en la VPS.

### Gmail SMTP para el MVP

1. Crea una cuenta Gmail exclusiva de MoveOut y activa la verificación en dos pasos.
2. En [Contraseñas de aplicaciones de Google](https://myaccount.google.com/apppasswords), genera una contraseña de aplicación para MoveOut. Algunas cuentas de organizaciones o con Protección Avanzada no ofrecen esta opción. Consulta la [ayuda de Google](https://support.google.com/mail/answer/185833?hl=es).
3. Configura el `.env` local o la bóveda de secretos. Usa la dirección completa de la cuenta como usuario y remitente. En `SMTP_PASSWORD` coloca la contraseña de aplicación de 16 caracteres, sin espacios.

El ejemplo permanece comentado para que cada entorno configure sus propias credenciales.

```dotenv
# SMTP_HOST=smtp.gmail.com
# SMTP_PORT=587
# SMTP_USERNAME=cuenta.moveout@gmail.com
# SMTP_PASSWORD=<contraseña-de-aplicación>
# SMTP_FROM_EMAIL=cuenta.moveout@gmail.com
# SMTP_USE_SSL=false
# SMTP_STARTTLS=true
# SMTP_TIMEOUT_SECONDS=10
```

Gmail admite STARTTLS en el puerto 587 según su [configuración SMTP](https://support.google.com/mail/answer/7104828?hl=es). La cuenta tiene límites de envío y Google puede restringir actividad inusual. Esta opción sirve para una demostración de bajo volumen. Revisa los [límites de Gmail](https://support.google.com/mail/answer/22839?hl=es) y revoca la contraseña de aplicación cuando deje de usarse.

### Alternativa con Brevo

Brevo ofrece hasta 300 envíos diarios en su plan gratuito, sujeto a la activación de la cuenta y del servicio transaccional. Revisa sus [límites vigentes](https://help.brevo.com/hc/es/articles/208580669-FAQ-Cu%C3%A1les-son-los-l%C3%ADmites-del-plan-Gratuito). Elige un solo proveedor para cada entorno.

1. Crea una cuenta gratuita en Brevo y activa el envío de correos transaccionales.
2. En **Configuración → SMTP y API**, genera una clave SMTP. Copia el login SMTP que muestra la cuenta y guarda la clave: se usa como contraseña SMTP. No uses la contraseña de la cuenta ni una clave API. Consulta la [guía oficial de SMTP de Brevo](https://help.brevo.com/hc/es/articles/7924908994450-Enviar-emails-transaccionales-con-Brevo-SMTP).
3. Configura un remitente permitido en Brevo y usa su dirección en `SMTP_FROM_EMAIL`.
4. Si todavía no tienes un dominio, Brevo puede reemplazar temporalmente el dominio del remitente por una dirección propia. Esto sirve para la demostración del MVP, pero el remitente será distinto al configurado y la entregabilidad puede ser menos consistente. Para un remitente propio y estable, autentica un dominio que controle el equipo o la institución; Brevo no permite autenticar direcciones públicas como Gmail o Yahoo. Revisa sus [requisitos de autenticación](https://help.brevo.com/hc/en-us/articles/16045394674066-Troubleshooting-Domain-authentication).

Para Brevo, prepara este bloque en el `.env` local, ignorado por Git, o en la bóveda de secretos del entorno. No compartas la clave ni la guardes en el repositorio.

```dotenv
# SMTP_HOST=smtp-relay.brevo.com
# SMTP_PORT=587
# SMTP_USERNAME=<login-SMTP-mostrado-en-Brevo>
# SMTP_PASSWORD=<clave-SMTP-generada-en-Brevo>
# SMTP_FROM_EMAIL=<remitente-configurado-en-Brevo>
# SMTP_USE_SSL=false
# SMTP_STARTTLS=true
# SMTP_TIMEOUT_SECONDS=10
```

El puerto 587 usa STARTTLS. Para la configuración de Brevo no actives `SMTP_USE_SSL`; deja `SMTP_USE_SSL=false` y `SMTP_STARTTLS=true`. El backend permite omitir usuario y contraseña en otros relays, pero Brevo requiere el login SMTP y su clave.

- No actives `SMTP_USE_SSL` y `SMTP_STARTTLS` a la vez; el backend rechaza esa combinación al iniciar.
- No guardes secretos en `.env.example`, Compose versionado, documentación, logs ni commits.

Después de configurar el proveedor elegido en `.env`, recrea el servicio para aplicar las variables.

```powershell
docker compose up -d --force-recreate api
docker compose ps
```

Prueba el envío con una cuenta ya registrada y un buzón que controles mediante `POST /api/v1/auth/password/forgot` con `{"email":"tu-correo-de-prueba"}`. El endpoint devuelve `503 EMAIL_DELIVERY_UNAVAILABLE` si SMTP no está configurado. Con SMTP disponible responde `202` para no revelar si el correo existe. El mensaje se envía después de la respuesta y solo si la cuenta está registrada. Confirma la recepción en el buzón, ya que `202` no garantiza la entrega. Ante un fallo, el backend registra un mensaje genérico y no el correo ni el token.

## 3. Límites que ya aplica el backend

El `ProcessRateLimiter` actual se mantiene como defensa adicional. Sus valores predeterminados son por IP y además por correo normalizado o hash del token, según la ruta:

| Método y ruta | Límite local actual | Identificadores locales |
| --- | ---: | --- |
| `POST /api/v1/auth/register` | 5 cada 15 min | IP y correo normalizado |
| `POST /api/v1/auth/login` | 10 cada 15 min | IP y correo normalizado |
| `POST /api/v1/auth/password/forgot` | 3 cada 15 min | IP y correo normalizado |
| `POST /api/v1/auth/password/reset` | 5 cada 15 min | IP y hash del token |
| `POST /api/v1/auth/refresh` | 20 cada 15 min | IP y hash del token |
| `POST /api/v1/auth/logout` | 20 cada 15 min | IP y hash del token |

Este contador vive en memoria de cada proceso API: se reinicia al reiniciar el proceso y no coordina entre réplicas. El proxy debe agregar límites distribuidos por IP que se compartan entre todas las réplicas API. No quites el límite local: ambos controles se complementan. El proxy no necesita leer correos, contraseñas ni tokens del cuerpo.

Configura una política global, por ruta y por IP, con ventana de 900 segundos y estos umbrales: `register=5`, `login=10`, `password/forgot=3`, `password/reset=5`, `refresh=20` y `logout=20`. Cada ruta tiene su propio contador. La decisión compartida debe almacenarse en Redis o en el servicio distribuido de rate limit que ofrezca el gateway; si el almacenamiento central no está disponible, falla cerrado para estas rutas de autenticación o aplica un límite de emergencia documentado.

### Selección del modo compartido

- Un `limit_req_zone` de Nginx comparte su zona de memoria entre workers de esa instancia, pero no entre varias instancias Nginx. Además usa un algoritmo leaky-bucket de tasa promedio y ráfaga, que no equivale exactamente a las cuotas por ventana de 15 minutos de la tabla. Puede añadirse para limitar ráfagas, pero no lo presentes como sustituto de la cuota global exacta. [Documentación oficial de Nginx](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html).
- Si hay varias instancias de proxy o se necesitan estas cuotas exactas, activa el límite global del gateway con almacenamiento Redis compartido. Envoy Gateway distingue expresamente límites locales por instancia de límites globales mediante un Rate Limit Service y Redis. [Rate limiting global en Envoy Gateway](https://gateway.envoyproxy.io/docs/concepts/rate-limiting/).

### Conectar el proxy sin confiar en cabeceras falsas

1. Expón HTTPS en el proxy y deja la API/PostgreSQL accesibles solo desde la red privada del proxy. En producción elimina el puerto público de la API o ciérralo en el firewall; el puerto publicado en el Compose local es solo para desarrollo.
2. El proxy debe reemplazar `X-Forwarded-For` y `X-Forwarded-Proto` con valores derivados de la conexión recibida. No confíes en esos encabezados si el cliente puede enviarlos directamente.
3. Uvicorn actualmente inicia sin una lista explícita de proxies de confianza. Configura `--forwarded-allow-ips` con la IP o red privada real del proxy, y no uses `*`. Por ejemplo, en el comando de arranque: `uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=172.30.0.2`. Cambia `172.30.0.2` por la dirección reservada realmente en la red Docker. Uvicorn admite direcciones y redes confiables; confiar en cualquier origen permitiría falsificar la IP del cliente. [Configuración oficial de Uvicorn](https://uvicorn.dev/settings/), [guía de despliegue](https://uvicorn.dev/deployment/).
4. Cada política del gateway debe devolver HTTP `429` y `Retry-After`. Mantén el formato de error del contrato: `{"error":{"code":"RATE_LIMITED","message":"Demasiadas solicitudes","details":[],"request_id":"..."}}`. Evita que el proxy devuelva HTML o `503` por cuota excedida.
5. Prueba en staging desde una IP de prueba distinta a la del equipo: excede cada cuota, confirma que la petición se rechaza antes de llegar al backend y que el contador se comparte entre réplicas. Comprueba también `Retry-After`, el JSON de error y que el proxy no registre cuerpos de autenticación.

## 4. Variables opcionales del proxy

No hay una variable universal de Compose para definir estos contadores: sus nombres y formato dependen del gateway escogido. Guarda la conexión Redis y credenciales del gateway como secretos del despliegue; no las añadas al `.env.example` como valores reales. Documenta en el repositorio el proxy final, sus rutas, cuotas, política ante caída de Redis y rangos de IP confiables cuando se decida la infraestructura.
