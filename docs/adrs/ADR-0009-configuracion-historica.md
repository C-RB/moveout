# ADR-0009 — Configuraciones históricas no recuperables

- Fecha: 2026-12-17
- Estado: Aceptado por el responsable de #25; revisión de equipo e implementación pendientes de verificación.
- Numeración: ADR-0009 en el [registro de ADR](README.md).
- Responsable: Andrés Álvarez
- Referencias: RNF-15; ADR-0001; #25, #27, #28, #44, #45

## Contexto

La configuración efectiva de instantes antiguos puede haber sido sobrescrita; la versión informada no permite reconstruirla por sí sola.

## Decisión

Usar configuración efectiva verificable cuando exista. Conservar versión local, revisión observada por servidor, instante original y discrepancias. No inventar snapshots ni bloquear automáticamente flujos normales. No construir event sourcing ni reprocesamiento histórico generalizado en esta etapa. No trasladar hechos o recompensas al día actual por recepción tardía.

## Alternativas consideradas

Reconstrucción completa requiere cambios transversales; fingir configuración histórica vulnera trazabilidad.

## Consecuencias y límites

RNF-15 sigue vigente: cuando no pueda cumplirse, registrar desviación normativa explícita, no conformidad ficticia. La política no autoriza resultados inventados ni desbloquea dependencias indispensables. La solución histórica definitiva queda pendiente de coordinación.

## Criterios de verificación

Probar configuración actual y pendiente, eventos tardíos, fronteras lógicas y ausencia de datos históricos fabricados.

## Evidencia

**Implementación en backend.** [`_limite_en`](../../backend/app/modules/usage/application/sincronizar_uso.py#L30) y [`SincronizarUso._evaluar`](../../backend/app/modules/usage/application/sincronizar_uso.py#L139) usan la configuración disponible en el instante original. [`calcular_dia_logico`](../../backend/app/shared/logical_day.py#L41) fija el día lógico y [`SqlConfigVersionRepository.current`](../../backend/app/modules/sync/infrastructure/config_version_repository.py#L14) aporta la revisión observada. El evento conserva `config_version` y `occurred_at`; la conciliación persiste la revisión, el resultado y la incertidumbre detectable.

**Pruebas ejecutadas.** [`test_configuracion_pendiente_y_evento_de_otro_dia`](../../backend/tests/test_sincronizacion_uso.py#L203), [`test_historia_sobrescrita_conserva_uso_sin_declarar_limite`](../../backend/tests/test_sincronizacion_uso.py#L357), [`test_tardio_no_usa_eventos_posteriores_ni_modifica_reconciliacion`](../../backend/tests/test_sincronizacion_uso.py#L310), [`test_contexto_posterior_no_se_atribuye_al_evento_tardio`](../../backend/tests/test_sincronizacion_uso.py#L340).

**Desviación de RNF-15.** Cuando la zona o el límite histórico no son verificables, #25 conserva el evento y omite el disparo por límite diario. La revisión observada identifica la configuración consultada; las reglas se reevalúan según #23. La reconstrucción de configuraciones sobrescritas y la paridad histórica en Android quedan pendientes.

[Huella Git, entorno y alcance de la evidencia](README.md#evidencia-de-implementación-de-25). La aprobación de la decisión no acredita cumplimiento del código.

### Remediación H03 aprobada el 2026-12-17

La auditoría obtuvo `SIN_DISPARADOR` con un límite vigente de un minuto tras dos ediciones de la pendiente. Se descartó usar la revisión del recurso y la fecha de edición como sustitutos de la fecha de vigencia. El backend registra únicamente el inicio de vigencia del límite y zona efectivos. Las ediciones de pendientes conservan ese dato. Si se materializa una pendiente, conserva su frontera original. Las filas anteriores sin una frontera verificable conservan la evaluación histórica conservadora. La versión informada por Android y la revisión observada se registran, con independencia de su discrepancia.

**Verificación del implementador.** [`test_editar_pendiente_conserva_limite_efectivo`](../../backend/tests/test_sincronizacion_uso.py#L535), [`test_editar_zona_pendiente_conserva_zona_efectiva`](../../backend/tests/test_sincronizacion_uso.py#L622), [`test_zona_y_reinicio_pendientes_rigen_desde_su_frontera`](../../backend/tests/test_sincronizacion_uso.py#L578), [`test_limite_actual_identifica_la_vigencia_sin_depender_de_revision_cliente`](../../backend/tests/test_sincronizacion_uso.py#L658). Queda pendiente la auditoría diferencial.

### Remediación H09 aprobada el 2026-12-17

La auditoría reprodujo que el downgrade de la migración 0012 eliminaba las marcas de vigencia (`limite_diario.configuracion_vigente_desde` y `configuracion.zona_vigente_desde`), de modo que un re-upgrade posterior dejaba sin evidencia la frontera de vigencia y #25 clasificaba el evento como históricamente incierto. **Las marcas de vigencia son evidencia histórica que no debe eliminarse mediante downgrade.**

El downgrade de 0012 ahora rechaza, de forma atómica y **antes de cualquier modificación destructiva**, cuando cualquiera de las dos marcas contiene información que se perdería (es decir, es no nula), emitiendo un error explícito que identifica la pérdida de evidencia de vigencia como motivo del rechazo. Se conservan las protecciones anteriores (reconciliaciones no nulas) y el resto del downgrade. No se eliminan ni ponen a NULL las marcas, no se crean respaldos automáticos y no se inventa una estrategia de reconstrucción posterior.

**Verificación.** [`test_migracion_0012_downgrade.py`](../../backend/tests/test_migracion_0012_downgrade.py) cubre, sobre PostgreSQL real y bases descartables: el escenario original (límite efectivo de 1 minuto con marca no nula: downgrade rechazado y #25 sigue evaluando y disparando el evento de 60 s sin clasificarlo como históricamente incierto), marca solo de límite, solo de zona, ambas, configuración pendiente sin lotes recibidos, filas históricas con marcas NULL (downgrade permitido), base compatible (downgrade y re-upgrade exitosos), reconciliaciones incompatibles, UUID sin incompatibilidad de tipos (documentado) y enteros fuera del rango anterior (rechazo atómico por conversión de tipos).
