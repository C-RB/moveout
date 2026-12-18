# ADR-0007 — Orden temporal, idempotencia y atomicidad de ingesta

- Fecha: 2026-12-17
- Estado: Aceptado por el responsable de #25; revisión de equipo e implementación pendientes de verificación.
- Numeración: ADR-0007 en el [registro de ADR](README.md).
- Responsable: Andrés Álvarez
- Referencias: RNF-08–10; #25; Ack, BatchResult

## Contexto

Los lotes offline pueden llegar desordenados, contener errores individuales y repetirse concurrentemente.

## Decisión

Evaluar eventos nuevos válidos cronológicamente con desempate estable y devolver resultados en orden original. Identidad por usuario y event_id; preservar received_at y resultado original en reintentos compatibles; rechazar incompatibles. Mantener mapeo local inequívoco por usuario. Preferir una transacción por lote y bloqueo existente por usuario; aislar rechazos esperados y revertir ante fallo inesperado. JSON ilegible 400; lote inválido o evento no correlacionable 422; errores individuales correlacionables en results con HTTP 200.

## Alternativas consideradas

Procesar por recepción distorsiona la evaluación; transacciones independientes pueden dejar efectos parciales ante fallos inesperados.

## Consecuencias y límites

Aclarar alcance del HTTP 409 general en el contrato; no eliminarlo sin justificación. Determinar instante de evaluación y desempate según fuentes vigentes. No alterar intervenciones reconciliadas ni recompensas confirmadas por llegadas tardías. Migraciones de identidad deben preservar referencias existentes.

## Criterios de verificación

Probar lotes mixtos, orden, UUID repetidos, concurrencia, rollback, aislamiento y estabilidad de acuses.

## Evidencia

**Implementación en backend.** [`leer_lote_uso`](../../backend/app/modules/usage/api/lote_schemas.py#L103) valida el sobre y los UUID de correlación antes de escribir. [`SincronizarUso.ejecutar`](../../backend/app/modules/usage/application/sincronizar_uso.py#L57) determina el original en el orden de entrada y conserva ese orden en la respuesta. [`SincronizarUso._evaluar`](../../backend/app/modules/usage/application/sincronizar_uso.py#L139) ordena los nuevos por `occurred_at` y UUID. [`RepositorioSqlLoteUso.bloquear`](../../backend/app/modules/usage/infrastructure/repositorio_lote.py#L19) y [`RepositorioSqlLoteUso.guardar`](../../backend/app/modules/usage/infrastructure/repositorio_lote.py#L108) comparten la transacción. [`0012`](../../backend/alembic/versions/0012_sincroniza_eventos_uso.py#L3) establece identidad y referencia foránea por propietario. La [ficha #25](../contrato-API.md#contrato-25--implementado-en-backend) clasifica los conflictos individuales y reserva HTTP 409 para el lote completo.

**Pruebas ejecutadas.** [`test_json_y_uuid_no_correlacionable_rechazan_el_lote`](../../backend/tests/test_sincronizacion_uso.py#L45), [`test_error_individual_preserva_los_eventos_validos`](../../backend/tests/test_sincronizacion_uso.py#L64), [`test_idempotencia_por_usuario_y_primer_payload_del_lote`](../../backend/tests/test_sincronizacion_uso.py#L74), [`test_lotes_concurrentes_comparten_un_solo_efecto`](../../backend/tests/test_sincronizacion_uso.py#L122), [`test_reglas_acumuladas_orden_cronologico_y_reconciliacion`](../../backend/tests/test_sincronizacion_uso.py#L91), [`test_fallo_despues_de_insertar_revierte_lote_completo`](../../backend/tests/test_sincronizacion_uso.py#L231).

**Verificación adicional.** Se probó instalación desde una base vacía y migración 0011 → 0012 → 0011 → 0012 con datos previos. Se verificaron acuse, UUID y referencia preservados, aislamiento por propietario y rechazo del downgrade cuando perdería conciliaciones nuevas. La carga representativa de RNF-10 sigue pendiente.

[Huella Git, entorno y alcance de la evidencia](README.md#evidencia-de-implementación-de-25). La aprobación de la decisión no acredita cumplimiento del código.

### Remediación H06 aprobada el 2026-12-17

La auditoría persistió `NaN` e `Infinity` porque la igualdad con `trunc` no basta para números especiales. La revisión local 0012 usa columnas `numeric` con restricciones PostgreSQL de finitud, valor entero y mínimos de 0, 0 y 1 para segundos, aperturas y versión, respectivamente. Segundos también mantiene el tope de duración de la sesión. Usar `numeric` permite rechazar fracciones en la restricción antes de que una asignación a un tipo entero las redondee. Los adaptadores de historial, saldo y métricas devuelven enteros. Se preservan las claves compuestas y la referencia por propietario.

**Verificación del implementador.** [`test_postgres_rechaza_consumo_no_entero_o_no_finito`](../../backend/tests/test_historial_uso.py#L196), [`test_postgres_respeta_minimos_y_serializa_enteros_grandes`](../../backend/tests/test_historial_uso.py#L206). La auditoría diferencial queda pendiente.

### Remediación H09 (integridad del downgrade) 2026-12-17

El downgrade de 0012 amplía sus precondiciones atómicas: además de rechazar cuando existen reconciliaciones nuevas, rechaza cuando las marcas de vigencia (`limite_diario.configuracion_vigente_desde` o `configuracion.zona_vigente_desde`) son no nulas, para no perder evidencia histórica. Se verificó el rechazo atómico (revisión en 0012, columnas y datos intactos, marcas con su valor exacto) y el downgrade/re-upgrade compatibles sobre PostgreSQL real y bases descartables.
