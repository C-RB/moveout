# ADR-0008 — Nivel aplicado provisional

- Fecha: 2026-12-17
- Estado: Aceptado por el responsable de #25; revisión de equipo e implementación pendientes de verificación.
- Numeración: ADR-0008 en el [registro de ADR](README.md).
- Responsable: Andrés Álvarez
- Referencias: RF-03, RF-14, RF-16, RNF-19; #25, #31, #54

## Contexto

El esquema exige applied_level no nulo antes de disponer de evidencia de permisos o entrega.

## Decisión

Inicializar requested_level con el nivel configurado y applied_level con el solicitado, como valor provisional. Crear en PENDING con contador cero y sin aplazamiento, limitación ni recompensas. La evidencia de presentación y degradación corresponde a #54 y las acciones a #31.

## Alternativas consideradas

Hacer applied_level nullable exigiría modificar el contrato público; afirmar aplicación efectiva sin evidencia sería incorrecto.

## Consecuencias y límites

Los consumidores no deben interpretar applied_level inicial como éxito de entrega. Documentar semántica y coordinar integración con #54; no implementar dicho contrato aquí.

## Criterios de verificación

Probar valores iniciales, ausencia de evidencia inventada y compatibilidad con acciones y entrega.

## Evidencia

**Implementación en backend.** [`SincronizarUso._evaluar`](../../backend/app/modules/usage/application/sincronizar_uso.py#L139) obtiene el nivel configurado. [`RepositorioSqlLoteUso.guardar`](../../backend/app/modules/usage/infrastructure/repositorio_lote.py#L108) escribe el mismo valor inicial en `nivel_solicitado` y `nivel_aplicado`; el estado inicial y el contador usan los valores por defecto de [`intervencion`](../../backend/alembic/sql/0001_esquema_inicial.sql#L293). La [ficha #25](../contrato-API.md#contrato-25--implementado-en-backend) documenta el valor aplicado como provisional.

**Pruebas ejecutadas.** [`test_reglas_acumuladas_orden_cronologico_y_reconciliacion`](../../backend/tests/test_sincronizacion_uso.py#L91), [`test_ingesta_espera_configuracion_bloqueada_y_usa_el_nivel_confirmado`](../../backend/tests/test_sincronizacion_uso.py#L431), [`test_pausa_aceptada_y_entrega_usan_el_id_definitivo`](../../backend/tests/test_sincronizacion_uso.py#L278).

**Pendiente de integración.** Las pruebas verifican la creación y el uso del ID definitivo en #54. La aplicación efectiva del nivel, los permisos y la presentación quedan sujetos a verificación en Android.

[Huella Git, entorno y alcance de la evidencia](README.md#evidencia-de-implementación-de-25). La aprobación de la decisión no acredita cumplimiento del código.
