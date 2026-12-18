# Registro de decisiones arquitectónicas de MoveOut

Los ADR locales se guardan en este directorio con el formato `ADR-NNNN-tema.md`. La numeración
incluye las decisiones publicadas externamente. Las referencias permiten seguir requisitos,
decisiones, implementación y evidencia de pruebas.

## Decisiones existentes

- [ADR-0001 — Arquitectura local-first y reconciliación de eventos](https://docs.google.com/document/d/161Ak688bHdaN6NFe7JKNIKSYFFdjscmlCdNalDCXfj8/edit) · documento externo, revisión 2.0.
- ADR-0002 — Ruleta y recompensas · identificador referenciado en ADR-0001, texto fuera del repositorio.
- ADR-0003 — Eficiencia energética · identificador referenciado en ADR-0001, texto fuera del repositorio.

## Límite documental de ADR-0001 a ADR-0003 (contrato #45)

El texto primario de ADR-0001 es un documento externo y ADR-0002/ADR-0003 no tienen copia local
accesible en el repositorio. Conforme a DEC-045-020, el contrato #45 continuó con el SRS, los
contratos #25, #27, #28, #39, #40, #44 y #45, los ADR locales y el código de la base efectiva
37498899ae6dc8b13b30568ef6230ac9a29de1ea. No se reconstructó el contenido ausente ni se alteraron
los flujos de sincronización o ruleta. Cuando la zona, el reinicio o el límite histórico no son
verificables se aplica la degradación explícita de DEC-045-005 (avance acreditable con
`historial_incompleto` o 500 `INTERNAL_ERROR` si el periodo de una fila no puede representarse).
El cotejo documental con las fuentes primarias de ADR-0001 a ADR-0003 queda pendiente de sus
responsables.

## Decisiones del contrato #25

Decisiones aprobadas por Andrés Álvarez el 17-12-2026. Los seis adjuntos conservan sus decisiones
y criterios de verificación. Su numeración definitiva comienza en ADR-0004 para conservar los
identificadores previos de ruleta y eficiencia energética.

- [ADR-0004 — Atribución temporal del consumo](ADR-0004-atribucion-temporal.md)
- [ADR-0005 — Evaluación y ciclo de vida de intervenciones](ADR-0005-ciclo-intervenciones.md)
- [ADR-0006 — Reconciliación de intervenciones offline](ADR-0006-reconciliacion-offline.md)
- [ADR-0007 — Orden temporal, idempotencia y atomicidad de ingesta](ADR-0007-ingesta-idempotente.md)
- [ADR-0008 — Nivel aplicado provisional](ADR-0008-nivel-aplicado.md)
- [ADR-0009 — Configuraciones históricas no recuperables](ADR-0009-configuracion-historica.md)

## Fuentes

- [SRS MoveOut, revisión 2.3](https://docs.google.com/document/d/1es3Opw9EvmoRHhEoFAaQYJQ59ihf1dcSNQtlOzANzYM/edit).
- [Contrato #25, API v1.6](../contrato-API.md#contrato-25--implementado-en-backend).
- [Diseño del sistema](../SDD-moveout.md#funcionamiento-sin-conexión).

## Evidencia de implementación de #25

- **Base de integración** `579b07a7a187b04172fbc1c9012b6f9cca7eb879`.
- **Árbol de implementación evaluado** `94d6a8d6c5a0d00ce1da8bb0272218628631e045`, sin commit de implementación.
- **Entorno** PostgreSQL 16.16 y Alembic 0012. La ejecución dirigida de `pytest -q tests/test_sincronizacion_uso.py tests/test_evaluacion_uso.py` aprobó 45 pruebas. La suite completa, repartida en cuatro grupos de `pytest -q`, aprobó 803.
- **Alcance** La evidencia corresponde a la implementación del backend. La auditoría independiente, la revisión de equipo, el PR y las pruebas de paridad y presentación en Android quedan pendientes.

### Evidencia de la remediación de #25

- El árbol completo de la auditoría inicial fue `0b7befe58e924eb1956e12d656a521068d83ff84`. Su veredicto fue `CHANGES_REQUIRED`.
- H01, H03, H04 y H06 se reprodujeron antes del cambio. La remediación en PostgreSQL 16.16 aprobó 136 pruebas dirigidas y los 850 nodos de la suite, sin omisiones ni duplicados.
- El oráculo de H04 enumeró las ocupaciones de un dominio discreto de cuatro posiciones para 1.540 ternas de restricciones. Las pruebas separadas cubrieron precisión fraccionaria y particiones.
- Se verificaron la instalación de 0012 desde una base vacía, la ida y vuelta sobre 0011 con datos y el rechazo atómico de una reversión que eliminaría conciliaciones. La verificación corresponde al implementador. La auditoría diferencial sigue pendiente.
