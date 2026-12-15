# Configuración de SMTP y límites compartidos en el proxy

Esta guía corresponde al backend MoveOut en Docker Compose. El repositorio configura SMTP y límites locales por proceso, pero aún no define un proxy de producción. La publicación usa HTTPS en el proxy y mantiene PostgreSQL y la API en una red privada.

## 1. Publicar la versión de Términos

La versión candidata inicial es `2026-12-15`; el borrador está en [Términos y Condiciones v1](terminos-condiciones-v1.md). La API exige que `CURRENT_TERMS_VERSION` coincida con una fila de `version_terminos`. No configures la variable ni habilites el registro hasta que el borrador esté revisado, los campos pendientes estén completos y el texto exacto esté publicado en esa tabla. Si la variable apunta a una fila inexistente, el registro falla con `500 TERMS_VERSION_UNAVAILABLE`.

Al publicar la versión aprobada:

1. Inserta el texto final, sin cambios, en `version_terminos.version_terminos` y `version_terminos.texto` con el identificador `2026-12-15`.
2. Configura `CURRENT_TERMS_VERSION=2026-12-15` en el entorno del servicio API.
3. Recrea el contenedor API y confirma que el cliente presenta y envía ese mismo identificador como `terms_version`.
4. No edites una fila ya aceptada por usuarios. Para cualquier cambio del texto, publica un nuevo identificador y apunta la variable a esa versión.

La aceptación de Términos no reemplaza el aviso de privacidad ni concede permisos de Android o consentimientos opcionales.

## 2. Configurar SMTP

Solicita al proveedor de correo host, puerto, remitente autorizado y credenciales SMTP. Para producción usa una contraseña de aplicación o credencial SMTP dedicada, con TLS, y limita su alcance al envío. No uses ni compartas la contraseña personal de una cuenta.

Agrega estas variables al `.env` local, ignorado por Git, o a la bóveda de secretos del entorno:

```dotenv
SMTP_HOST=smtp.proveedor.example
SMTP_PORT=587
SMTP_USERNAME=moveout-notificaciones@example.cl
SMTP_PASSWORD=<secreto-entregado-por-el-proveedor>
SMTP_FROM_EMAIL=moveout-notificaciones@example.cl
SMTP_USE_SSL=false
SMTP_STARTTLS=true
SMTP_TIMEOUT_SECONDS=10
```

Requisitos de configuración:

- `SMTP_HOST` y `SMTP_FROM_EMAIL` deben estar configurados para habilitar recuperación.
- `SMTP_USERNAME` y `SMTP_PASSWORD` se configuran juntos o se dejan ambos vacíos.
- Para STARTTLS, usa normalmente el puerto 587, `SMTP_USE_SSL=false` y `SMTP_STARTTLS=true`.
- Para SMTPS, usa el puerto indicado por el proveedor (normalmente 465), `SMTP_USE_SSL=true` y `SMTP_STARTTLS=false`.
- No actives `SMTP_USE_SSL` y `SMTP_STARTTLS` a la vez; el backend rechaza esa combinación al iniciar.
- No guardes secretos en `.env.example`, Compose versionado, documentación, logs ni commits.

Compose ya pasa estas variables al contenedor `api`. Después de cambiarlas, recrea el servicio:

```powershell
docker compose up -d --force-recreate api
docker compose ps
```

Prueba el envío con una cuenta y un buzón de prueba controlado. `POST /api/v1/auth/password/forgot` devuelve `503 EMAIL_DELIVERY_UNAVAILABLE` si SMTP no está configurado; cuando está configurado responde `202` para no revelar si el correo existe. El envío ocurre después de la respuesta, por lo que el `202` no garantiza que el proveedor haya entregado el mensaje: confirma recepción en el buzón de prueba. Ante un fallo de envío, el backend registra un mensaje genérico y no el correo ni el token.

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
