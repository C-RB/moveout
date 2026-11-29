# MoveOut

Aplicación Android de bienestar digital que interrumpe el uso prolongado del teléfono con pausas activas guiadas.

Proyecto de la asignatura ICC733-1, Universidad de La Frontera. Este repositorio contiene el módulo de ejercicios y pausas.

## Características

- Catálogo de ejercicios con configuración personal y exclusión.
- Pausas guiadas por cámara con conteo automático de repeticiones, o en modo manual.
- Procesamiento de video exclusivamente en el dispositivo: no se envía ni se almacena.

## Tecnologías

| Capa | Tecnologías |
|---|---|
| Interfaz | TypeScript, ReactLynx |
| Android | Kotlin, CameraX, MediaPipe Pose Landmarker |
| API | Python, FastAPI, Pydantic, SQLAlchemy |
| Datos | PostgreSQL, Alembic |
| Infraestructura | Docker Compose |

## Arquitectura

Arquitectura cliente-servidor.

```mermaid
flowchart LR
    subgraph Teléfono
        UI[Interfaz ReactLynx] <-->|Módulo nativo| Host[Host Kotlin<br/>CameraX y MediaPipe]
    end
    UI -->|JSON| API[API FastAPI]
    API --> DB[(PostgreSQL)]
```

- **Aplicación:** las pantallas dependen de interfaces de datos, con una implementación simulada y otra que consume la API.
- **Detección de postura:** el módulo nativo obtiene los puntos del cuerpo y los validadores en TypeScript cuentan las repeticiones.
- **Backend:** monolito modular. Cada módulo se divide en `api`, `application`, `domain` e `infrastructure`.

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
- Teléfono con Android 8 o superior (la cámara no funciona en emulador)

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
