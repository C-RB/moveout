# ADR-0006 — Reconciliación de intervenciones offline

- Fecha: 2026-12-17
- Estado: Aceptado por el responsable de #25; revisión de equipo e implementación pendientes de verificación.
- Numeración: ADR-0006 en el [registro de ADR](README.md).
- Responsable: Andrés Álvarez
- Referencias: ADR-0001; RNF-08–09, RNF-15, RNF-19; #25, #31, #36–38, #54; A.4

## Contexto

Android puede presentar una intervención con configuración distinta a la disponible en backend. Los eventos dependientes requieren una referencia definitiva.

## Decisión

Conservar evento, UUID local y discrepancia. Si existen causas legítimas verificables, crear o recuperar una intervención definitiva y devolver el mapeo estable. Si no existen causas verificables, aceptar el uso válido y devolver intervention_id=null con local_intervention_id conservado; el resultado es definitivo para ese reintento. No fabricar causas, entrega ni recompensas. Si solo el backend detecta la condición, registrar cuando corresponda sin afirmar presentación ni notificar retroactivamente.

## Alternativas consideradas

Descartar toda intervención local pierde trazabilidad; aceptar causas arbitrarias del cliente compromete integridad y elegibilidad.

## Consecuencias y límites

La reconciliación sin destino deja operaciones dependientes sin recurso definitivo: Android debe resolverlas sin reintentos infinitos ni convertir automáticamente pausas en manuales. La política concreta de cola requiere coordinación. Una ampliación de UsageEvent para evidencia local requiere aprobación adicional; no está autorizada por este ADR.

## Criterios de verificación

Probar coincidencia, discrepancia verificable y no verificable, mapeo estable, ausencia de entrega ficticia y de recompensas.

## Evidencia

**Implementación en backend.** [`SincronizarUso._evaluar`](../../backend/app/modules/usage/application/sincronizar_uso.py#L139) conserva la referencia local, crea el recurso cuando la evaluación del servidor lo sustenta y guarda el resultado sin destino cuando falta evidencia. [`SincronizarUso._repetir`](../../backend/app/modules/usage/application/sincronizar_uso.py#L115) devuelve el mapeo persistido y reconoce una intervención histórica ya vinculada al evento.

**Pruebas ejecutadas.** [`test_reglas_acumuladas_orden_cronologico_y_reconciliacion`](../../backend/tests/test_sincronizacion_uso.py#L91), [`test_reconciliacion_sin_destino_no_se_reevalua_ni_se_reasigna`](../../backend/tests/test_sincronizacion_uso.py#L108), [`test_legado_con_causas_persistidas_conserva_mapeo`](../../backend/tests/test_sincronizacion_uso.py#L322), [`test_version_y_reglas_vigentes_sin_inventar_entrega_o_causas_locales`](../../backend/tests/test_sincronizacion_uso.py#L216).

**Alcance parcial.** El esquema vigente solo aporta `local_intervention_id`, así que una discrepancia sin evidencia persistida se confirma sin recurso definitivo. La propuesta de transmitir evidencia local figura en la [ficha #25](../contrato-API.md#contrato-25--implementado-en-backend) y queda sujeta a revisión. Android debe cerrar las dependencias sin destino y evitar la repetición de presentaciones. Las pruebas de HTTP y persistencia carecen de mediciones de presentación en el dispositivo.

[Huella Git, entorno y alcance de la evidencia](README.md#evidencia-de-implementación-de-25). La aprobación de la decisión no acredita cumplimiento del código.
