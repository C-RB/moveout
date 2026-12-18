# ADR-0004 — Atribución temporal del consumo

- Fecha: 2026-12-17
- Estado: Aceptado por el responsable de #25; revisión de equipo e implementación pendientes de verificación.
- Numeración: ADR-0004 en el [registro de ADR](README.md).
- Responsable: Andrés Álvarez
- Referencias: RF-06, RF-07, RNF-15; #25, #27, #13–14

## Contexto

Una sesión puede cruzar una ventana o frontera diaria sin informar la distribución exacta de usage_seconds.

## Decisión

Atribuir el consumo completo a intervalos que contienen toda la sesión; cero sin solapamiento; en solapamiento parcial, usage_seconds × duración solapada / duración total. Usar aritmética determinista y una política de redondeo que conserve el total en particiones complementarias. Documentar que es una estimación. Reutilizar cálculos existentes compatibles; no modificar contratos ajenos unilateralmente.

## Alternativas consideradas

Atribuir todo al inicio o al fin introduce sesgo de frontera; capturar intervalos efectivos sería más preciso pero requiere evolución del cliente.

## Consecuencias y límites

La estimación puede diferir del consumo real. La política de redondeo concreta y la semántica de eventos distintos solapados quedan pendientes de verificación; no deduplicar por tiempo ni asumir independencia por UUID.

## Criterios de verificación

Probar fronteras, conservación del total, ventanas móviles y paridad futura Android/backend.

## Evidencia

**Implementación en backend.** [`atribuir`](../../backend/app/modules/usage/domain/evaluacion.py#L16) usa fracciones exactas de microsegundos. [`uso_en_intervalo`](../../backend/app/modules/usage/domain/evaluacion.py#L25) calcula la ocupación mínima compatible y devuelve un indicador de solapamiento. [`SincronizarUso._evaluar`](../../backend/app/modules/usage/application/sincronizar_uso.py#L139) usa esa atribución en la ventana móvil y en el día lógico, y registra `uso_solapado` en la conciliación.

**Pruebas ejecutadas.** [`test_atribucion_en_microsegundos_conserva_el_total_sin_redondear`](../../backend/tests/test_evaluacion_uso.py#L18), [`test_overlap_usa_cota_inferior_sin_sumar_dos_veces`](../../backend/tests/test_evaluacion_uso.py#L34); [`test_ventana_movil_prorratea_sesion_en_el_borde_e_ignora_aperturas`](../../backend/tests/test_sincronizacion_uso.py#L296), [`test_limite_compartido_prorratea_en_frontera_y_excluye_otras_apps`](../../backend/tests/test_sincronizacion_uso.py#L145).

**Límite y pendiente.** La ocupación mínima puede ser inferior al consumo real si los consumos solapados eran independientes. Falta evidencia de captura que permita resolver esa ambigüedad y verificar la paridad de Android con el backend.

[Huella Git, entorno y alcance de la evidencia](README.md#evidencia-de-implementación-de-25). La aprobación de la decisión no acredita cumplimiento del código.

### Remediación H04 aprobada el 2026-12-17

La auditoría reprodujo 40 s donde los intervalos completos `[0,40)` y `[20,60)` prueban 60 s. La cadena completa `[0,25)`, `[20,45)`, `[40,65)` devolvía 25 s en lugar de 65 s. El máximo por grupo solapado quedó descartado porque pierde consumo demostrable.

La política vigente minimiza la medida ocupada que satisface las restricciones de consumo dentro de cada intervalo recortado. El algoritmo ordena por extremo derecho, mide la cobertura y llena el déficit en los huecos más a la derecha. En una solución óptima que ya contiene la ocupación elegida, se pueden desplazar hasta esos huecos las posiciones libres usadas más a la izquierda. La cobertura de restricciones anteriores permanece fija. Para una restricción posterior, su extremo derecho es al menos el actual, y desplazar una posición hacia la derecha no la expulsa por el extremo izquierdo. Por inducción, existe una solución óptima que contiene todas las elecciones.

El backend usa fracciones exactas de microsegundos. El ordenamiento y las búsquedas binarias cuestan O(n log n) operaciones aritméticas; cada segmento se agrega y se elimina como máximo una vez, con O(n) memoria. El coste depende de las sesiones y del tamaño de las fracciones, sin recorrer unidades de tiempo. Una sesión conserva su total bajo prorrateo en intervalos complementarios. Las cotas de varias sesiones pueden diferir al cambiar la partición. La telemetría parcial no ubica descansos internos y se conserva el criterio de descanso entre sesiones. La paridad con Android queda pendiente.

**Verificación del implementador.** [`test_cobertura_voraz_contra_oraculo_exhaustivo`](../../backend/tests/test_evaluacion_uso.py#L72), [`test_minimo_con_prorrateo_exacto_en_intervalos_complementarios`](../../backend/tests/test_evaluacion_uso.py#L59); [`test_solapamiento_demostrable_dispara_sin_perder_eventos`](../../backend/tests/test_sincronizacion_uso.py#L555), [`test_lote_de_cien_con_solapamientos_y_ventana_historica`](../../backend/tests/test_sincronizacion_uso.py#L640). La auditoría diferencial queda pendiente.

### Remediación H08 aprobada el 2026-12-17

La auditoría diferencial reprodujo una regresión de rendimiento: con 2.000 sesiones históricas densas y un lote de 100 eventos, la petición completa pasó de 1,30–1,34 s (árbol anterior) a 4,10–4,35 s. La instrumentación atribuyó el coste dominante a las operaciones repetidas con `Fraction` en `uso_en_intervalo` (≈3,76 s de cobertura sobre 205.050 visitas a sesiones), no a la corrección funcional del algoritmo de cobertura mínima.

Se añadió una **vía rápida exacta para restricciones de consumo completo**. Cuando todas las sesiones que aportan restricción están completamente utilizadas —`usage_seconds × 1 000 000 == duración de la sesión en microsegundos`, con aritmética entera exacta—, el consumo mínimo demostrable equivale a la **medida de la unión temporal** de sus intervalos recortados: cada intervalo debe ocuparse íntegramente y la ocupación mínima que satisface todas las restricciones es exactamente su unión. La vía rápida representa los extremos como enteros en microsegundos (reutilizando `MICROSEGUNDO`), recorta a la ventana evaluada, ordena y fusiona intervalos semiabiertos, y convierte a `Fraction` de segundos **solo en la frontera**, sin construir `Fraction` por sesión. El indicador `solapado` se calcula con el mismo criterio que la vía general (orden por extremo derecho y comparación estricta `inicio < fin_anterior`).

La selección entre vías es **determinista y basada en propiedades reales**: si existe alguna sesión parcial o una mezcla de completas y parciales, se conserva la vía general de cobertura mínima con prorrateo exacto ([`uso_en_intervalo_general`](../../backend/app/modules/usage/domain/evaluacion.py#L75)), que permanece intacta como referencia. No se usan aproximaciones de punto flotante, no se asume uso completo por redondeo y no se convierten timestamps a microsegundos con aritmética flotante.

**Verificación.** [`test_via_rapida_equivale_a_via_general_en_sesiones_completas`](../../backend/tests/test_evaluacion_uso.py#L121) cubre sesiones disjuntas, contiguas, solapadas, idénticas, contenidas, cadenas transitivas, extremos iguales, duración cero, recorte por ventana, corte temporal, fronteras de microsegundos y frontera de día lógico; [`test_restricciones_mixtas_conservan_la_via_general`](../../backend/tests/test_evaluacion_uso.py#L202) confirma que los casos mixtos conservan la vía general; [`test_via_rapida_coincide_con_oraculo_de_union_en_sesiones_completas`](../../backend/tests/test_evaluacion_uso.py#L175) añade un oráculo independiente de unión por máscaras de bits. Se conserva el oráculo exhaustivo de H04. El benchmark comparativo (mismas condiciones, PostgreSQL 16.16, 5 repeticiones, mediana y rango) reduce la cobertura de 2.000 sesiones completas de ≈2,87 s a ≈0,29 s (−90 %) y la petición completa de ≈4,13 s a ≈1,26–1,30 s, recuperando el orden del árbol anterior (0,46 s / 1,30–1,34 s). Los casos parcial y mixto confirman que la vía general no se alteró.
