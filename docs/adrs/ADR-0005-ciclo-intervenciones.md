# ADR-0005 — Evaluación y ciclo de vida de intervenciones

- Fecha: 2026-12-17
- Estado: Aceptado por el responsable de #25; revisión de equipo e implementación pendientes de verificación.
- Numeración: ADR-0005 en el [registro de ADR](README.md).
- Responsable: Andrés Álvarez
- Referencias: RF-06–08, RF-11–16; #25, #29–31, #39–40; A.4

## Contexto

Una condición puede permanecer satisfecha durante varios eventos y varias reglas pueden coincidir.

## Decisión

LONG_SESSION acumula uso de la misma app hasta descanso suficiente; FREQUENT_USE utiliza ventana móvil de consumo. Evaluar límite diario compartido con extensiones confirmadas aplicables. Consolidar causas simultáneas en una intervención por evento; permitir lista de reglas vacía solo si el límite diario dispara. Evitar intervenciones activas redundantes por app, respetar aplazamientos, pausas en curso y limitaciones vigentes; permitir redisparo tras resolución cuando corresponda. No crear cooldown arbitrario ni reiniciar aplazamientos.

## Alternativas consideradas

Disparar por cada evento satura al usuario; disparar únicamente al primer cruce puede impedir nuevas intervenciones legítimas.

## Consecuencias y límites

La condición satisfecha no equivale a autorización de redisparo. La clasificación exacta de estados activos y el tratamiento de discrepancias offline deben verificarse con el ciclo existente; no alterar #31 ni #40.

## Criterios de verificación

Probar reglas simultáneas, descanso igual al mínimo, límite diario sin reglas, estados activos y redisparo tras resolución.

## Evidencia

**Implementación en backend.** [`uso_sesion_larga`](../../backend/app/modules/usage/domain/evaluacion.py#L60) acumula uso hasta el descanso configurado. [`SincronizarUso._evaluar`](../../backend/app/modules/usage/application/sincronizar_uso.py#L139) reúne reglas activadas y límite diario en una intervención por evento. [`RepositorioSqlLoteUso.activas`](../../backend/app/modules/usage/infrastructure/repositorio_lote.py#L89) identifica estados que inhiben el redisparo y [`RepositorioSqlLoteUso.recompensas`](../../backend/app/modules/usage/infrastructure/repositorio_lote.py#L76) lee las recompensas confirmadas aplicables al usuario, día e instante.

**Pruebas ejecutadas.** [`test_reinicio_de_sesion_larga`](../../backend/tests/test_evaluacion_uso.py#L29); [`test_limite_compartido_prorratea_en_frontera_y_excluye_otras_apps`](../../backend/tests/test_sincronizacion_uso.py#L145), [`test_limite_y_reglas_coincidentes_y_acciones_existentes`](../../backend/tests/test_sincronizacion_uso.py#L158), [`test_limitacion_vence_en_la_frontera_del_dia`](../../backend/tests/test_sincronizacion_uso.py#L188), [`test_pausa_aceptada_y_entrega_usan_el_id_definitivo`](../../backend/tests/test_sincronizacion_uso.py#L278), [`test_saldo_confirmado_de_pausa_coincide_con_reglas_state`](../../backend/tests/test_sincronizacion_uso.py#L463).

**Discrepancia externa.** #38 puede registrar una recompensa para una pausa no calificable según RF-07. El saldo confirmado conserva esas concesiones. La elegibilidad, el cupo consumido y la posible discrepancia de `Reward.source_id` con A.6 corresponden a #38 (Camilo). La atribución por recepción en #40 corresponde a Viviana. La atribución de uso en fronteras de #13 y la reanudación en Android (#31) tienen coordinación pendiente.

[Huella Git, entorno y alcance de la evidencia](README.md#evidencia-de-implementación-de-25). La aprobación de la decisión no acredita cumplimiento del código.

### Remediación H01 aprobada el 2026-12-17

La auditoría observó que la recalificación del origen dejaba un saldo de 65 minutos en #13 y un umbral de 60 minutos en #25 para el mismo saldo confirmado. Se descartó esa recalificación. La elegibilidad corresponde al otorgamiento. #25 lee una vez cada recompensa persistida del usuario y día lógico hasta `occurred_at` inclusive. Las decisiones sin recompensa no aportan minutos. Una concesión indebida sigue siendo un defecto del otorgamiento. Su importe confirmado permanece en el saldo hasta una corrección autorizada.

**Verificación del implementador.** [`test_saldo_confirmado_de_pausa_coincide_con_reglas_state`](../../backend/tests/test_sincronizacion_uso.py#L463), [`test_saldo_excluye_concesiones_ajenas_y_decisiones_denegadas`](../../backend/tests/test_sincronizacion_uso.py#L514), [`test_solo_cuenta_concesiones_confirmadas_antes_del_instante`](../../backend/tests/test_sincronizacion_uso.py#L258). La auditoría diferencial queda pendiente.
