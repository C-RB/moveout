# MoveOut

Aplicación Android de bienestar digital que ayuda a regular el uso del teléfono: detecta el uso
prolongado, interviene de forma gradual y propone pausas activas guiadas.

Proyecto de la asignatura ICC733-1, Universidad de La Frontera.

## Características

- **Reglas de uso:** sesiones largas, uso frecuente y límite diario por aplicación.
- **Intervenciones graduales:** recomendación, insistencia o limitación temporal.
- **Modos de contexto:** configuración según el lugar o la actividad.
- **Pausas activas:** catálogo de ejercicios personalizable, guiado por cámara o en modo manual.
- **Ruleta y recompensas:** tipo de pausa al azar y extensiones de tiempo controladas por el servidor.
- **Seguimiento:** métricas de uso, rachas, desafíos y trofeos.
- **Privacidad:** el video se procesa solo en el dispositivo; no se envía ni se almacena.

## Tecnologías

| Capa | Tecnologías |
|---|---|
| Interfaz | TypeScript, ReactLynx |
| Android | Kotlin, CameraX, MediaPipe Pose Landmarker, Room, WorkManager |
| API | Python, FastAPI, Pydantic, SQLAlchemy |
| Datos | PostgreSQL, Alembic |
| Infraestructura | Docker Compose |

## Arquitectura

Cliente-servidor, con un cliente que prioriza el funcionamiento local: las reglas se evalúan en el
teléfono y las operaciones se sincronizan cuando hay conexión.

```mermaid
flowchart LR
    subgraph Teléfono
        UI[Interfaz ReactLynx] <-->|Módulos nativos| Host[Host Kotlin<br/>monitoreo, cámara y MediaPipe]
        Host <--> Local[(Almacenamiento local)]
    end
    Host <-->|HTTPS y JSON| API[API FastAPI]
    API <--> DB[(PostgreSQL)]
```

- **Aplicación:** pantallas y lógica separadas por función, con el acceso a datos detrás de interfaces y la
  cámara en módulos nativos.
- **Backend:** monolito modular. Cada módulo se divide en `api`, `application`, `domain` e
  `infrastructure`.
- **Módulos:** cuentas; contextos y reglas; uso e intervenciones; pausas y verificación; ruleta y
  recompensas; gamificación y métricas.

## Estructura

```
backend/    API y migraciones
frontend/   Interfaz de la aplicación
android/    Aplicación anfitriona
scripts/    Compilación y datos de desarrollo
```

## Instalación

### Requisitos

- Docker y Docker Compose
- Node.js 22 o superior
- JDK 17 o superior y Android SDK
- Teléfono con Android 10 o superior (la cámara no funciona en emulador)

### Backend

Crear el archivo de entorno y definir las contraseñas:

```bash
cp .env.example .env
```

Levantar los servicios:

```bash
docker compose up -d --build
```

La API queda disponible en `http://localhost:8100` y su documentación en `http://localhost:8100/docs`.

Para desarrollo se pueden cargar datos de prueba. Los revisores de esos ejercicios son ficticios, por lo que no deben usarse en producción.

```bash
docker compose exec -T db psql -U moveout -d moveout < scripts/datos-de-prueba.sql
```

### Aplicación

Instalar las dependencias:

```bash
npm install --prefix frontend
```

Compilar con datos simulados:

```bash
./scripts/build-android.sh
```

O compilar conectada al backend local, que requiere los datos de prueba:

```bash
./scripts/build-android.sh --api
adb reverse tcp:8100 tcp:8100
```

Instalar en el teléfono conectado por USB:

```bash
adb install -r android/app/build/outputs/apk/debug/app-debug.apk
```

La conexión local usa HTTP y es solo para desarrollo; un despliegue requiere HTTPS.

## Pruebas

Con la base de datos en ejecución:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend && ../.venv/bin/python -m pytest
```
