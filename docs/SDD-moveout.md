# Software Design Document

## Arquitectura

Se adopta una arquitectura cliente-servidor modular. El cliente Android emplea Clean Architecture (presentación, aplicación, dominio e infraestructura), un enfoque local-first y un host nativo Kotlin. FastAPI se implementa como monolito modular con separación de responsabilidades y PostgreSQL como almacén transaccional central. La dependencia de las reglas de dominio respecto de frameworks se evita mediante puertos e interfaces. Esta decisión mantiene el procesamiento local, reduce complejidad de operación y permite sustituir adaptadores sin modificar los casos de uso.
Kotlin funciona para el ciclo de vida Android, módulos nativos y servicios que operan fuera de las pantallas; y FastAPI con Python y Pydantic para la API REST. El canal de integración entre TypeScript y Kotlin se basa en Native Modules con contratos tipados.
El repositorio de referencia técnica de integración es [https://github.com/andres-alvarez19/moveout-concept-probe](https://github.com/andres-alvarez19/moveout-concept-probe) ; constituye un recurso asociado a esta decisión, sin sustituir los criterios de aceptación y evidencias verificables.

## Funcionamiento sin conexión

El cliente persiste en Room/SQLite la configuración efectiva versionada, catálogo e instrucciones de ejercicios requeridos, eventos y una cola de operaciones por usuario con UUID inmutable, instante original, tipo, dependencias y estado. Los casos de uso Kotlin evalúan reglas localmente y pueden emitir intervenciones sin red. WorkManager programa sincronización diferible cuando existen conectividad y autenticación válidas; no actúa como motor de monitoreo continuo. El backend acepta reintentos idempotentes, resuelve relaciones entre evento, intervención, pausa y resultado, y devuelve identificadores definitivos. Los nuevos giros y las recompensas finales son exclusivos del servidor.

## Componentes del backend

El backend es un monolito modular FastAPI. Cada contexto mantiene cuatro capas (API con APIRouter/Pydantic, aplicación, dominio e infraestructura con repositorios SQLAlchemy) y se despliega como una sola unidad sobre PostgreSQL. Sus módulos de negocio son:

* Autenticación y cuentas.
* Contextos y reglas.
* Ingesta de uso e intervenciones.
* Catálogo de pausas y resultados de verificación.
* Ruleta y recompensas.
* Gamificación y métricas.

Las transacciones se delimitan por caso de uso. Las recompensas verifican origen, elegibilidad, cupo diario compartido y unicidad en una operación atómica. Las rutas externas respetan Contratos API MoveOut v1.6.

## Modelo de datos

El modelo lógico de persistencia contempla Cuenta, ConfiguraciónVersionada, Contexto, Regla, EventoUso, Intervención, Pausa, ResultadoVerificación, GiroRuleta, ConcesiónTiempo y entidades de gamificación. Las relaciones conservan usuario propietario, evento originador y dependencias entre operaciones. En PostgreSQL se imponen claves foráneas e índices por usuario y periodo; se añaden restricciones de unicidad para UUID de operación y origen causal de concesiones. Las transacciones controlan el máximo diario compartido y el día lógico del usuario. SQLAlchemy 2.x representa el acceso a datos y Alembic aplica migraciones versionadas. En el dispositivo Room/SQLite guarda solo datos operativos indispensables; el detalle del esquema físico, cardinalidades y periodos de retención se mantiene trazable a los requisitos de privacidad de la SRS.

## Consistencia y tolerancia a fallos

Toda operación sincronizable utiliza UUID estable y conserva origen, marca temporal UTC, versión de configuración y dependencias. La cola local persiste hasta confirmación definitiva; ante error reintenta el mismo UUID. Se envían los recursos según el orden causal evento → intervención → pausa → resultado. El backend resuelve identificadores y conflictos sin duplicar recursos. En giros y concesiones, las restricciones únicas y transacciones PostgreSQL impiden repetir resultados o superar el máximo diario compartido. La atribución temporal se determina por zona horaria y hora de reinicio de origen, conforme a RNF-15. La pérdida de red o expiración de token no elimina datos pendientes.

## Integración con el dispositivo Android

La integración con el sistema operativo se realiza exclusivamente mediante Native Modules tipados que exponen estas operaciones:

* Consultar el estado de permisos.
* Abrir los ajustes correspondientes del sistema.
* Recuperar el resumen de uso autorizado.
* Consultar la intervención activa.
* Iniciar una sesión de ejercicios con MediaPipe.
* Consultar el estado de sincronización.

Los adaptadores Kotlin controlan permisos y ciclo de vida. Monitoreo e intervenciones permanecen independientes de las pantallas y se ejecutan dentro de los límites de Android. Cámara y MediaPipe utilizan una capa nativa local. Repositorio técnico: [https://github.com/andres-alvarez19/moveout-concept-probe](https://github.com/andres-alvarez19/moveout-concept-probe).

## Seguridad, privacidad y permisos

La seguridad y la privacidad se aplican como controles transversales:

* Transporte: toda comunicación cliente-backend utiliza HTTPS.
* Autenticación: el backend valida identidad y autorización por recurso; las contraseñas se conservan como hashes irreversibles.
* Sesiones: access token de hasta 15 minutos y refresh token de hasta 30 días, con rotación e invalidación (RNF-07).
* Credenciales locales: almacenamiento protegido mediante mecanismos seguros de Android.
* Permisos: uso, superposición, cámara y ubicación se solicitan por finalidad; su revocación degrada únicamente la función afectada.
* Visión computacional: los fotogramas MediaPipe no se guardan ni transmiten.
* Operación: secretos fuera del código y registros sin contraseñas, tokens, secretos ni video.

Referencias: RNF-01, RNF-05 a RNF-07, RNF-14, RNF-16 y RNF-17.

## Diagramas

![Figura A-01. Contexto del sistema (C4 nivel 1)](img/Diagrama_C4_N1.png)

*Frontera de MoveOut, usuario, aplicación Android, API y dependencias externas.*

![Figura A-02. Contenedores del sistema (C4 nivel 2)](img/Diagrama_C4_N2.png)

*Aplicación móvil, backend FastAPI, persistencia y comunicaciones entre contenedores.*

![Figura A-03a. Componentes del cliente Android (C4 nivel 3)](img/Diagrama_C4_N3_Movil.png)

*Descomposición interna del cliente móvil LynxJS, Kotlin, MediaPipe y sincronización.*

![Figura A-03b. Componentes del backend (C4 nivel 3)](img/Diagrama_C4_N3_API.png)

*Descomposición del monolito modular FastAPI y sus responsabilidades.*

![Figura A-04. Casos de uso de MoveOut](img/CU-MoveOut.png)

*Complemento funcional de actores y funcionalidades; no sustituye la vista de contexto.*

![Figura A-05. Proceso de negocio BPMN](img/Diagrama_BPMN.png)

*Flujo de negocio asociado al funcionamiento e intervención de MoveOut.*

![Figura A-06a. Modelo de base de datos](img/bd-moveout.png)

*Estructura de persistencia y relaciones de datos del sistema.*

