# Configuración de SMTP y del proxy

Esta guía describe el envío de correos de MoveOut y la protección de las rutas de autenticación. Docker Compose incluye la API y PostgreSQL. El proxy de producción se configura en la infraestructura del despliegue.

## Correo de recuperación

La API envía un token de recuperación por SMTP. Actualmente no procesa correos entrantes. El proveedor puede ser Gmail para una demostración de bajo volumen o un servicio transaccional como Brevo.

### Configurar Gmail

1. Usa una cuenta dedicada al proyecto y activa la verificación en dos pasos.
2. Genera una contraseña de aplicación desde [la cuenta de Google](https://myaccount.google.com/apppasswords). La opción puede no estar disponible en cuentas administradas o con Protección Avanzada. Consulta la [ayuda de Google](https://support.google.com/mail/answer/185833?hl=es).
3. En el archivo `.env` local, completa las variables con la dirección y la contraseña de aplicación. Escríbela sin espacios.

```dotenv
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=cuenta.moveout@gmail.com
SMTP_PASSWORD=<contraseña-de-aplicación>
SMTP_FROM_EMAIL=cuenta.moveout@gmail.com
SMTP_USE_SSL=false
SMTP_STARTTLS=true
SMTP_TIMEOUT_SECONDS=10
```

El puerto 587 utiliza STARTTLS. Gmail también admite el puerto 465 con TLS implícito, para el que se configura `SMTP_USE_SSL=true` y `SMTP_STARTTLS=false`. Consulta los [servidores y límites de Gmail](https://developers.google.com/workspace/gmail/imap/imap-smtp).

### Usar Brevo

Si el equipo dispone de un remitente admitido por Brevo, activa el servicio transaccional, genera una clave SMTP y copia el login SMTP indicado en el panel. Para un remitente propio estable, autentica el dominio siguiendo la [guía de Brevo](https://help.brevo.com/hc/en-us/articles/16045394674066-Troubleshooting-Domain-authentication).

```dotenv
SMTP_HOST=smtp-relay.brevo.com
SMTP_PORT=587
SMTP_USERNAME=<login-SMTP>
SMTP_PASSWORD=<clave-SMTP>
SMTP_FROM_EMAIL=<remitente-admitido>
SMTP_USE_SSL=false
SMTP_STARTTLS=true
SMTP_TIMEOUT_SECONDS=10
```

Usa un solo bloque por entorno. Mantén `.env` fuera de Git y utiliza un gestor de secretos en producción. Las credenciales deben configurarse juntas. La API rechaza activar SSL y STARTTLS simultáneamente. Si una clave se compartió o quedó expuesta, revócala y genera otra.

### Aplicar y probar

Desde la raíz de `moveout`, recrea la API para cargar las variables.

```powershell
docker compose up -d --force-recreate api
docker compose ps
Invoke-RestMethod http://localhost:8100/health
```

Registra primero una cuenta de prueba con un buzón que controles. En Postman, envía `POST http://localhost:8100/api/v1/auth/password/forgot` con un cuerpo JSON.

```json
{"email":"cuenta@example.com"}
```

Con SMTP configurado, la respuesta es `202 REQUEST_ACCEPTED` exista o no la cuenta. Solo una cuenta registrada recibe el mensaje. Comprueba el buzón y la carpeta de spam. El token vence en un máximo de 15 minutos y se usa en `POST /api/v1/auth/password/reset` junto con `password` y `password_confirmation`. No compartas el token.

Si no hay servidor o remitente configurado, la API responde `503 EMAIL_DELIVERY_UNAVAILABLE`. Si recibes 202 y no llega el mensaje, verifica el registro de la cuenta, las credenciales, la conectividad al puerto SMTP y los registros de la API con `docker compose logs --tail 50 api`. El envío ocurre en segundo plano y un fallo se registra de forma genérica. La respuesta 202 no confirma la entrega.

## Límites de autenticación

La API limita solicitudes por IP y, según la ruta, por correo normalizado o hash del token. Cada proceso mantiene su propio contador en memoria. Los valores predeterminados se pueden ajustar en `.env`.

| Ruta bajo `/api/v1/auth` | Solicitudes por 15 minutos | Variable del límite |
| --- | ---: | --- |
| `/register` | 5 | `AUTH_REGISTER_LIMIT` |
| `/login` | 10 | `AUTH_LOGIN_LIMIT` |
| `/password/forgot` | 3 | `AUTH_PASSWORD_FORGOT_LIMIT` |
| `/password/reset` | 5 | `AUTH_PASSWORD_RESET_LIMIT` |
| `/refresh` | 20 | `AUTH_REFRESH_LIMIT` |
| `/logout` | 20 | `AUTH_LOGOUT_LIMIT` |

Las variables correspondientes `AUTH_*_WINDOW_SECONDS` definen las ventanas. Al superar un límite, la API devuelve 429 con `Retry-After`. Los contadores locales se reinician con el proceso y no se comparten entre réplicas.

## Proxy en producción

1. Termina HTTPS en el proxy y permite acceso público únicamente al proxy. Mantén la API y PostgreSQL en una red privada. Los puertos publicados en Compose son para desarrollo.
2. En el primer proxy de confianza, reemplaza las cabeceras de IP y protocolo recibidas del cliente. Si hay varios saltos, configura la cadena de proxies confiables según la infraestructura.
3. Configura Uvicorn con `--proxy-headers --forwarded-allow-ips` y las IP o redes privadas de los proxies confiables. El comando actual del contenedor no declara una lista explícita. Evita confiar en `*`.
4. Aplica límites por IP y ruta en el proxy. Si hay varias instancias, utiliza un servicio de límites globales con almacenamiento compartido, por ejemplo Redis con [Envoy Gateway](https://gateway.envoyproxy.io/docs/concepts/rate-limiting/). Define el comportamiento ante una caída del almacenamiento.
5. Configura respuestas 429 con `Retry-After` y el formato de error del [contrato API](contrato-API.md). Evita registrar cuerpos, contraseñas y tokens.

En el comando de arranque de la API, conserva la ejecución de migraciones y especifica la dirección real del proxy. El siguiente ejemplo usa una IP ilustrativa que debes reemplazar por la de tu red.

```sh
alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=172.30.0.2
```

### Ejemplo local con Nginx

Este ejemplo muestra un límite de ráfagas para recuperación. Requiere que Nginx pueda resolver `api:8000` en la red de Compose. No se instala automáticamente con el proyecto.

```nginx
# Dentro del bloque http
limit_req_zone $binary_remote_addr zone=recuperacion:10m rate=1r/m;

server {
    listen 8080;

    location = /api/v1/auth/password/forgot {
        limit_req zone=recuperacion burst=2 nodelay;
        limit_req_status 429;
        error_page 429 = @limite;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api:8000;
    }

    location @limite {
        default_type application/json;
        add_header Retry-After 60 always;
        return 429 '{"error":{"code":"RATE_LIMITED","message":"Demasiadas solicitudes","details":[],"request_id":"proxy"}}';
    }

    location / {
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api:8000;
    }
}
```

La zona de Nginx se comparte entre sus procesos de trabajo. Cada instancia mantiene su propia zona. El algoritmo regula la tasa media y las ráfagas, por lo que el ejemplo no reproduce la cuota de 3 solicitudes por 15 minutos. Para aplicar cuotas exactas entre instancias, configura un servicio global por ruta. Consulta la [documentación de límites de Nginx](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html).

Antes de publicar, comprueba desde una IP de prueba que la ruta excedida responde 429, que los contadores se comparten entre instancias y que la API recibe la IP real solo desde proxies confiables.

## Términos y migraciones

El registro exige la versión configurada en `CURRENT_TERMS_VERSION`. Para el MVP, `2026-12-15` se publica en la migración `0008`. Consulta [Términos y Condiciones](terminos-condiciones-v1.md). Una versión nueva requiere una migración con un identificador nuevo y la actualización de la configuración. Completa los datos pendientes del texto antes de un lanzamiento público.

### Bases antiguas de la rama de autenticación

Si una base local aplicó la antigua migración `0004` de términos, respáldala antes de intervenir. Comprueba que `alembic_version` sea `0004`, que exista el término `2026-12-15` y que falte `consentimiento.fecha_recepcion`. Solo si se cumplen las tres condiciones, detén la API y marca la revisión anterior antes de actualizar.

```powershell
docker compose stop api
docker compose run --rm --no-deps api alembic stamp 0003
docker compose run --rm --no-deps api alembic upgrade head
docker compose up -d api
```

Las bases que ya aplicaron `0004` de `develop` continúan desde su revisión actual. Si el esquema no coincide con las condiciones anteriores, revisa las migraciones antes de cambiar la marca.
