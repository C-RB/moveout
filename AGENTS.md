# AGENTS.md

Guía de convenciones para trabajar en este repositorio. Léela antes de tocar código y síguela en
cada cambio.

## Qué es MoveOut

App Android para cuidar el tiempo frente al teléfono: avisa cuando se superan los límites
configurados y propone pausas activas con ejercicios. La mayor parte de la lógica corre en el
teléfono (reglas, cámara y detección de postura) y se sincroniza con el servidor cuando hay
conexión. El video de la cámara se procesa solo en el dispositivo; no se guarda ni se envía.

## Idioma

Todo se escribe en español: código (nombres de tests, de funciones y de variables de dominio),
comentarios, mensajes de commit, documentación y las ramas. Quedan en inglés solo los términos
técnicos que no se traducen (`router`, `schema`, `cursor`, `ETag`) y los identificadores del
contrato de la API.

## Git

### Ramas

- `main`: producción.
- `develop`: rama de trabajo; todo lo nuevo sale de acá y vuelve a acá.
- Ramas de tarea con prefijo y kebab-case:
  - `feature/` para funcionalidad nueva
  - `fix/` para correcciones
  - `refactor/` para reorganizar sin cambiar el comportamiento
  - `style/` para ajustes visuales o de formato
  - `docs/` para documentación
  - `chore/` para tareas de mantenimiento

### Commits

Conventional Commits en español, en imperativo y presente. Formato:

```
tipo(scope): resumen corto
```

- Tipos: `feat`, `fix`, `docs`, `style`, `refactor`, `chore`.
- Scopes habituales: `backend`, `app` (la interfaz ReactLynx), `android`. Se omite el scope
  cuando el cambio cruza varias partes.
- El resumen va en minúscula, sin punto final, y describe lo que hace el cambio, no lo que se hizo.

Ejemplos:

```
feat(backend): agrega el registro de cobertura de uso
fix(app): corrige errores de guardado y ordena las pantallas
refactor: une el orden de la interfaz
```

## Estructura del proyecto

```
backend/    API FastAPI, migraciones y pruebas
frontend/   Interfaz de la app (TypeScript, ReactLynx)
android/    App Android que aloja la interfaz (Kotlin)
scripts/    Compilación y datos de prueba
```

## Backend

FastAPI + Pydantic + SQLAlchemy + Alembic, sobre PostgreSQL.

### Arquitectura

Un único servicio dividido en módulos por dominio (`exercises`, `gamification`, `health`,
`pauses`, `usage`). Cada módulo separa capas, de adentro hacia afuera:

```
modules/<dominio>/
  domain/           Entidades y contratos, sin dependencias del framework
  application/      Servicios que orquestan los casos de uso
  infrastructure/   Modelos SQLAlchemy e implementaciones de repositorios
  api/              Router, schemas de Pydantic y dependencias de FastAPI
```

`shared/` guarda lo transversal: autenticación, errores, paginación, configuración y acceso a
datos.

### Reglas por capa

- **`domain/`** es puro: solo `dataclasses(frozen=True)` para las entidades, `Protocol` para los
  repositorios y funciones puras de reglas de negocio. No importa FastAPI ni SQLAlchemy.
- **`application/`** coordina entidades y repositorios. Recibe los repositorios por el
  constructor y los guarda en atributos privados (`self._exercises`).
- **`infrastructure/`** adapta las filas de la base a las entidades. Las columnas y tablas van en
  español (`ejercicio`, `usuario_id`, `nombre`); los atributos de las entidades, en inglés
  (`id`, `name`). La conversión fila → entidad va en una función `_to_entity`.
- **`api/`** define `router.py` (endpoints), `schemas.py` (modelos Pydantic de entrada y salida) y
  `dependencies.py` (inyección con `Depends`).

### Convenciones de la API

- Prefijo de versión `/api/v1`; solo `/health` vive en la raíz.
- Errores con `ApiError(status, code, details)` y códigos en mayúscula:
  `RESOURCE_NOT_FOUND`, `VALIDATION_ERROR`, `INVALID_CURSOR`, `VERSION_CONFLICT`.
- Paginación por cursor con `encode_cursor` / `decode_cursor`. Límites en `shared/pagination.py`
  (`DEFAULT_LIMIT = 20`, `MAX_LIMIT = 100`).
- Concurrencia optimista con `ETag` / `If-Match` para los recursos que se editan.
- Las respuestas envuelven el contenido en `data` (`ExerciseListOut`, `PreferenceResponse`, etc.),
  con `pagination` y `error` según corresponda.

## Frontend

TypeScript con ReactLynx (no es web). Revisa `frontend/src/components/README.md` antes de crear
una pieza nueva.

### Estructura

```
src/
  api/          Cliente HTTP, tipos y repositorios (interfaces)
  components/   Piezas reutilizables de la interfaz
  features/     Pantallas y hooks por funcionalidad
  hooks/        Hooks transversales
  mocks/        Repositorios con datos simulados
  navigation/   Navegación y rutas
  theme/        Tokens, tipografía y layout
```

### Convenciones

- El acceso a datos va detrás de interfaces de repositorio (`ExerciseRepository`,
  `PreferenceRepository`, …). `mocks/` ofrece implementaciones simuladas para compilar sin la API.
- Estilos desde `theme/tokens.ts`; variantes de texto desde `theme/typography.ts`; espacios desde
  `theme/layout.ts`.
- Los imports de archivos propios llevan extensión `.js` (ESM): `import type { X } from './types.js'`.
- Verifica los tipos con `npm run typecheck --prefix frontend`.

### Lynx no es la web

- Usa `...fill` (`theme/layout.ts`) para ocupar el espacio libre, no `flex: 1`.
- Tamaños y radios con unidad: `'12px'`, nunca `12`.
- Estos errores no se ven al compilar: revisa la pantalla en el teléfono.

## Android

Kotlin, paquete `com.moveout.app`, con subpaquetes por responsabilidad (`camera`, `lynx`,
`module`, `pose`, `ui`). Aloja la interfaz ReactLynx y expone los módulos nativos (navegación y
pose) que consume el frontend. El procesamiento de la cámara (CameraX + MediaPipe) es local al
dispositivo.

## Pruebas

- Toda funcionalidad implementada debe traer sus tests correspondientes: no se entrega código nuevo
  sin cobertura que lo respalde.
- Antes de commitear, todos los tests deben pasar. Un cambio con tests en rojo no se commitea.

- Backend con `pytest` en `backend/tests/`. Son pruebas de integración con `TestClient` contra una
  base `moveout_test` que se crea y se migra sola (ver `conftest.py`).
- Los nombres de las pruebas van en español y describen el comportamiento:
  `test_lista_solo_ejercicios_publicados_con_el_formato_del_contrato`.
- Los datos de prueba se cargan con helpers de `conftest.py` (`create_user`, `create_exercise`,
  `create_context`); no se repite SQL en cada test.

```bash
cd backend && ../.venv/bin/python -m pytest
```

## Comandos útiles

```bash
# Backend
cp .env.example .env
docker compose up -d --build

# Frontend
npm install --prefix frontend
npm run typecheck --prefix frontend

# App Android (datos simulados)
./scripts/build-android.sh
```

Para el resto (cargar datos de prueba, compilar contra la API local, instalar en el teléfono),
revisa el `README.md`.
