# MoveOut

App Android para cuidar el tiempo que pasas en el teléfono. Cuando detecta que llevas mucho rato en una
aplicación, te avisa y te propone una pausa activa con ejercicios cortos.



## Qué hace

- Avisa cuando pasas los límites que configuraste: sesiones largas, uso frecuente o tiempo diario por aplicación.
- Insiste por etapas: primero te recomienda una pausa, después insiste y, si hace falta, limita la aplicación por un rato.
- Cambia las reglas según el contexto, por ejemplo en casa o en la universidad.
- Propone pausas con ejercicios de un catálogo que puedes personalizar. Se hacen con la cámara, que cuenta las
  repeticiones, o a mano.
- Tiene una ruleta que sortea el tipo de pausa o minutos extra. El servidor valida el resultado.
- Guarda tu racha, los desafíos y los trofeos.

El video de la cámara se procesa solo en el teléfono. No se guarda ni se envía.

## Tecnologías

| Parte | Tecnologías |
|---|---|
| Interfaz | TypeScript, ReactLynx |
| Android | Kotlin, CameraX, MediaPipe Pose Landmarker, Room, WorkManager |
| API | Python, FastAPI, Pydantic, SQLAlchemy |
| Datos | PostgreSQL, Alembic |
| Infraestructura | Docker Compose |

## Cómo está armado

La app hace casi todo en el teléfono (reglas, cámara y detección de postura) y se sincroniza con el servidor
cuando hay conexión.

```mermaid
flowchart LR
    subgraph Teléfono
        UI[Interfaz ReactLynx] <-->|Módulos nativos| Host[Código Kotlin<br/>monitoreo, cámara y MediaPipe]
        Host <--> Local[(Almacenamiento local)]
    end
    Host <-->|HTTPS y JSON| API[API FastAPI]
    API <--> DB[(PostgreSQL)]
```

La interfaz está en TypeScript y llama al código Kotlin a través de módulos nativos. El acceso a los datos
queda detrás de interfaces, así que se puede cambiar la API real por datos simulados.

El backend es un solo servicio dividido en módulos: cuentas, contextos y reglas, uso e intervenciones, pausas,
ruleta y recompensas, y gamificación. Cada módulo tiene sus carpetas `api`, `application`, `domain` e
`infrastructure`.

## Carpetas

```
backend/    API, migraciones y pruebas
frontend/   Interfaz de la app
android/    App Android que aloja la interfaz
scripts/    Compilación y datos de prueba
```

## Instalación

Necesitas:

- Docker y Docker Compose
- Node.js 20.19 o 22.12 en adelante
- JDK 17 o superior y el Android SDK
- Un teléfono con Android 10 o superior. En el emulador la cámara no funciona.
- Bash, para los scripts. En Windows sirve WSL o Git Bash.

Clona la rama `develop`, que es donde está el código:

```bash
git clone -b develop https://github.com/C-RB/moveout.git
cd moveout
```

### Backend

Crea el archivo de entorno, cambia la contraseña de PostgreSQL y configura un secreto JWT aleatorio de al menos 32 bytes:

```bash
cp .env.example .env
```

Puedes generar el valor de `JWT_SECRET` con `python3 -c "import secrets; print(secrets.token_hex(32))"`. Pégalo en `.env`; no lo guardes en el repositorio ni lo compartas.

Levanta los servicios. Al arrancar, la API crea las tablas sola:

```bash
docker compose up -d --build
```

La API queda en `http://localhost:8100` y su documentación en `http://localhost:8100/docs`. Si el puerto 8100
o el 5436 ya están ocupados, cámbialos con `API_PORT` y `DB_PORT` en el `.env`. Si cambias `DB_PORT`, ajusta
también el puerto de `DATABASE_URL`.

La base parte vacía, así que la app no muestra ejercicios. Para desarrollo puedes cargar ejercicios y trofeos
de ejemplo. Sus revisores están inventados, por eso no sirven fuera de desarrollo:

```bash
docker compose exec -T db psql -U moveout -d moveout < scripts/datos-de-prueba.sql
```

Antes de habilitar registros o recuperación de contraseñas, revisa [la configuración de Términos, SMTP y límites del proxy](docs/configuracion-smtp-y-proxy.md). La versión candidata de los Términos está en borrador y no debe activarse hasta publicar su texto aprobado en `version_terminos`.

### App

Gradle necesita saber dónde está el Android SDK. Define la variable `ANDROID_HOME` o crea el archivo
`android/local.properties` con la ruta:

```
sdk.dir=/ruta/al/Android/Sdk
```

En el teléfono, activa las opciones de desarrollador y la depuración USB. Con el cable conectado, `adb devices`
debe mostrarlo.

Instala las dependencias:

```bash
npm install --prefix frontend
```

Compila con datos simulados:

```bash
./scripts/build-android.sh
```

La primera vez se descarga el modelo de MediaPipe y las dependencias de Gradle, así que necesita internet.

O compila conectada al backend local, que necesita los datos de prueba:

```bash
./scripts/build-android.sh --api
adb reverse tcp:8100 tcp:8100
```

Instala en el teléfono conectado por USB:

```bash
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
```

El comando `adb reverse` hay que repetirlo cada vez que se reconecta el cable. La clave con la que la app habla
con la API vence a los 30 días: para renovarla, vuelve a compilar.

La conexión local usa HTTP y es solo para desarrollo. Una versión publicada tiene que usar HTTPS.

## Pruebas

Con la base de datos en marcha y el `.env` creado:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend && ../.venv/bin/python -m pytest
```
