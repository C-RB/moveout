# Configuración de SMTP y del proxy

## SMTP actual

La API de MoveOut envía correos de recuperación de contraseña mediante SMTP. En el entorno local revisado está configurado Gmail por el puerto 587 con STARTTLS, usuario, contraseña y remitente definidos. Las credenciales se guardan en el entorno y deben mantenerse fuera del repositorio.

La API no recibe correos ni consulta un buzón. Para recibir mensajes, la persona utiliza su proveedor de correo. Docker Compose ejecuta la API y PostgreSQL. El servidor SMTP lo proporciona Gmail y la API establece una conexión saliente hacia él.

### Configuración local

En el archivo `.env` de la raíz de `moveout`, configura las variables siguientes con una cuenta dedicada al proyecto.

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

Para generar la contraseña de aplicación, activa la verificación en dos pasos y entra en [Contraseñas de aplicaciones de Google](https://myaccount.google.com/apppasswords). Consulta la [ayuda de Google](https://support.google.com/accounts/answer/185833?hl=es) si la opción no está disponible. Copia la contraseña sin espacios. Si se expuso una clave, revócala y genera otra.

Compose pasa estas variables al contenedor de la API. Si se cambia el archivo `.env`, recrea el contenedor desde la raíz del proyecto.

```powershell
docker compose up -d --force-recreate api
docker compose ps
Invoke-RestMethod http://localhost:8100/health
```

Gmail también admite el puerto 465 con TLS implícito. En ese caso usa `SMTP_USE_SSL=true` y `SMTP_STARTTLS=false`. La API rechaza activar ambos modos a la vez y exige uno de ellos cuando se configuran credenciales SMTP. Consulta los [puertos de Gmail](https://developers.google.com/workspace/gmail/imap/imap-smtp).

### Funcionamiento de la recuperación

1. La persona solicita recuperar su contraseña con `POST /api/v1/auth/password/forgot` y su correo.
2. Si SMTP está configurado, la API responde 202 tanto para cuentas existentes como inexistentes.
3. Para una cuenta existente, la API guarda el hash de un token temporal y envía el token por correo en segundo plano.
4. La persona envía el token y su nueva contraseña a `POST /api/v1/auth/password/reset`. Al completar el cambio se revocan sus sesiones.

Para probar en Postman, registra primero una cuenta con un buzón que controles. En la solicitud de recuperación usa **Body → raw → JSON**.

```json
{"email":"cuenta@example.com"}
```

Después de recibir el correo, envía la solicitud de cambio con el token recibido.

```json
{
  "reset_token": "<token-recibido>",
  "password": "<nueva-frase-segura>",
  "password_confirmation": "<nueva-frase-segura>"
}
```

El token dura como máximo 15 minutos. Un 202 no confirma la entrega. Si faltan el servidor o el remitente, la API responde `503 EMAIL_DELIVERY_UNAVAILABLE`. Si el correo no llega, comprueba que la cuenta exista, revisa spam y consulta los registros con `docker compose logs --tail 50 api`. Los fallos de envío se registran de forma genérica para proteger los datos.

## Proxy de producción

El repositorio todavía no despliega un proxy. Compose publica los puertos locales de la API y PostgreSQL para desarrollo. El equipo debe configurar el proxy y la red al desplegar el servicio.

### Preparar la red y HTTPS

1. Publica únicamente el proxy con HTTPS y un certificado válido. Mantén PostgreSQL y la API en la red privada. Retira la publicación de sus puertos en el despliegue de producción.
2. Configura el proxy para reenviar las solicitudes a la API por su dirección privada, por ejemplo `http://api:8000` si comparten la red Docker.
3. En el primer proxy de confianza, reemplaza `X-Forwarded-For` y `X-Forwarded-Proto` con los valores de la conexión recibida. Si hay un balanceador anterior, configura explícitamente los saltos confiables.
4. Configura Uvicorn para aceptar esas cabeceras solo desde el proxy. Conserva las migraciones al iniciar la API. El comando siguiente usa una IP de ejemplo que debes sustituir por la dirección real del proxy.

```sh
alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=172.30.0.2
```

Evita `--forwarded-allow-ips=*`. El comando actual del contenedor no declara una lista explícita de proxies confiables.

### Configurar límites compartidos

La API limita cada ruta por IP y por correo normalizado o hash del token, según la operación. Los contadores viven en cada proceso y se reinician con él.

| Ruta bajo `/api/v1/auth` | Límite local predeterminado |
| --- | ---: |
| `/register` | 5 por 15 minutos |
| `/login` | 10 por 15 minutos |
| `/password/forgot` | 3 por 15 minutos |
| `/password/reset` | 5 por 15 minutos |
| `/refresh` | 20 por 15 minutos |
| `/logout` | 20 por 15 minutos |

Configura en el proxy límites por IP, método y ruta. Para compartir contadores entre instancias, utiliza un servicio de límites globales con almacenamiento compartido, como Redis con [Envoy Gateway](https://gateway.envoyproxy.io/docs/concepts/rate-limiting/). Define una política independiente por ruta y una respuesta ante fallos del almacenamiento. Mantén activos los límites locales de la API.

Configura el rechazo por cuota con HTTP 429, la cabecera `Retry-After` y el formato de error del [contrato API](contrato-API.md). El proxy debe evitar registrar cuerpos de autenticación y tokens.

### Ejemplo de límite con Nginx

Para un único Nginx, este fragmento ilustra cómo limitar ráfagas en la ruta de recuperación. Requiere acceso a `api:8000` desde la red del proxy. El bloque escucha HTTP para pruebas locales. En producción se debe configurar HTTPS y proteger la red.

```nginx
# Dentro de http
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

Nginx comparte la zona entre sus procesos de trabajo dentro de una instancia. El algoritmo regula la tasa media y las ráfagas. El ejemplo requiere configurar las demás rutas y no reproduce la cuota exacta de 3 solicitudes por 15 minutos. Consulta la [documentación de límites de Nginx](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html).

Antes de publicar, comprueba que las solicitudes atraviesen el proxy, que una cuota excedida devuelva 429 y que los contadores se compartan entre las instancias cuando corresponda. Verifica también que un cliente externo no pueda falsificar su IP mediante cabeceras.
