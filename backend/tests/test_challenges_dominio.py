import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.modules.gamification.domain.challenges import (
    CATALOGO_CANONICO,
    DayEvidence,
    DayState,
    PauseFact,
    evaluar_dia,
    evaluar_hidra_scroll,
    evaluar_objetivo_consciente,
    evaluar_semana_en_movimiento,
    evaluar_sin_aplazar,
    evaluar_variedad_en_movimiento,
    franja_de,
    seleccionar_codigo_desafio,
)

BASE = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)
DIA = date(2026, 10, 5)


def pausa(
    *,
    ocurrida: datetime = BASE,
    dia: date = DIA,
    franja: str | None = "MANANA",
    intervencion: uuid.UUID | None = None,
    tipo: str = "ESTIRAMIENTO_RAPIDO",
    spin_id: uuid.UUID | None = None,
    spin_type: str | None = "ESTIRAMIENTO_RAPIDO",
    spin_valid: bool = False,
    aplazada: bool = False,
    temporal_ok: bool = True,
    pause_id: uuid.UUID | None = None,
    result_id: uuid.UUID | None = None,
) -> PauseFact:
    return PauseFact(
        pause_id=pause_id or uuid.uuid4(),
        result_id=result_id or uuid.uuid4(),
        occurred_at=ocurrida,
        logical_day=dia if temporal_ok else None,
        franja=franja if temporal_ok else None,
        intervention_id=intervencion,
        pause_type=tipo,
        spin_id=spin_id,
        spin_type=spin_type,
        spin_valid=spin_valid,
        intervention_postponed=aplazada,
        temporal_verified=temporal_ok,
    )


def test_catalogo_canonico_tiene_los_cinco_desafios_ordenados_por_codigo():
    assert [d.code for d in CATALOGO_CANONICO] == [
        "HIDRA_SCROLL", "OBJETIVO_CONSCIENTE", "SEMANA_EN_MOVIMIENTO",
        "SIN_APLAZAR", "VARIEDAD_EN_MOVIMIENTO",
    ]
    assert {d.code: d.meta for d in CATALOGO_CANONICO} == {
        "HIDRA_SCROLL": 3, "SEMANA_EN_MOVIMIENTO": 5, "SIN_APLAZAR": 3,
        "VARIEDAD_EN_MOVIMIENTO": 3, "OBJETIVO_CONSCIENTE": 4,
    }


def test_seleccion_determinista_excluye_la_semana_anterior_si_hay_alternativa():
    usuario = uuid.UUID("11111111-1111-4111-8111-111111111111")
    lunes = date(2026, 10, 5)
    primero = seleccionar_codigo_desafio(usuario, lunes, CATALOGO_CANONICO)
    assert primero == seleccionar_codigo_desafio(usuario, lunes, list(reversed(CATALOGO_CANONICO)))
    segundo = seleccionar_codigo_desafio(usuario, lunes, CATALOGO_CANONICO, primero)
    assert segundo != primero
    # Tras un hueco (sin código anterior) vuelve a usar todos los candidatos.
    assert seleccionar_codigo_desafio(usuario, lunes, CATALOGO_CANONICO, None) == primero
    # Con un solo candidato, la repetición es inevitable.
    assert seleccionar_codigo_desafio(usuario, lunes, CATALOGO_CANONICO[:1], CATALOGO_CANONICO[0].code) == CATALOGO_CANONICO[0].code


@pytest.mark.parametrize("hora,esperada", [
    (6, "MANANA"), (11, "MANANA"), (12, "TARDE"), (17, "TARDE"),
    (18, "NOCHE"), (23, "NOCHE"), (0, "NOCHE"), (5, "NOCHE"),
])
def test_franja_por_hora_local(hora, esperada):
    instante = datetime(2026, 10, 5, hora, 30, tzinfo=UTC)
    assert franja_de(instante, "UTC") == esperada


def test_hidra_cuenta_un_impulso_por_intervencion_y_exige_las_tres_franjas():
    i1, i2, i3 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    misma = pausa(ocurrida=BASE, franja="MANANA", intervencion=i1)
    resultados = [
        misma,
        # Otra pausa de la misma intervención no aporta un segundo impulso.
        pausa(ocurrida=BASE + timedelta(hours=10), franja="NOCHE", intervencion=i1),
        pausa(ocurrida=BASE + timedelta(hours=4), franja="TARDE", intervencion=i2),
        pausa(ocurrida=BASE + timedelta(hours=8), franja="TARDE", intervencion=i3),
    ]
    incompleta = evaluar_hidra_scroll(resultados)
    assert incompleta.current == 2 and incompleta.completed is False
    assert incompleta.details["tarde"] is True and incompleta.details["noche"] is False

    i4 = uuid.uuid4()
    completa = evaluar_hidra_scroll(resultados + [
        pausa(ocurrida=BASE + timedelta(hours=8), franja="NOCHE", intervencion=i4),
    ])
    assert completa.completed is True
    assert completa.current == 3
    assert completa.completed_at == BASE + timedelta(hours=8)
    # Una pausa manual no acredita impulso.
    manual = evaluar_hidra_scroll([pausa(intervencion=None)])
    assert manual.current == 0 and manual.completed is False


def test_semana_en_movimiento_exige_cinco_pausas_y_tres_dias_distintos():
    dia1, dia2, dia3 = date(2026, 10, 5), date(2026, 10, 6), date(2026, 10, 7)
    mismo_dia = [pausa(ocurrida=BASE + timedelta(hours=i), dia=dia1, franja="MANANA") for i in range(5)]
    no_cumple = evaluar_semana_en_movimiento(mismo_dia)
    assert no_cumple.current == 5 and no_cumple.completed is False
    assert no_cumple.details["dias_distintos"] == 1

    repartidas = [
        pausa(ocurrida=BASE, dia=dia1),
        pausa(ocurrida=BASE + timedelta(hours=1), dia=dia1),
        pausa(ocurrida=BASE + timedelta(hours=2), dia=dia1),
        pausa(ocurrida=BASE + timedelta(days=1), dia=dia2),
        pausa(ocurrida=BASE + timedelta(days=2), dia=dia3),
    ]
    cumple = evaluar_semana_en_movimiento(repartidas)
    assert cumple.completed is True
    assert cumple.completed_at == BASE + timedelta(days=2)
    assert cumple.details["pausas_completadas"] == 5
    # Duplicar la misma pausa no la cuenta dos veces.
    duplicada = evaluar_semana_en_movimiento(repartidas + [repartidas[0]])
    assert duplicada.details["pausas_completadas"] == 5


def test_sin_aplazar_excluye_toda_la_intervencion_aplazada_y_las_manuales():
    aplazada = uuid.uuid4()
    validas = [uuid.uuid4(), uuid.uuid4(), uuid.uuid4()]
    pausas = [
        pausa(intervencion=validas[0], ocurrida=BASE),
        pausa(intervencion=validas[1], ocurrida=BASE + timedelta(hours=1)),
        pausa(intervencion=validas[2], ocurrida=BASE + timedelta(hours=2)),
        pausa(intervencion=aplazada, ocurrida=BASE + timedelta(hours=3), aplazada=True),
        pausa(intervencion=aplazada, ocurrida=BASE + timedelta(hours=4), aplazada=True),
        pausa(intervencion=None, ocurrida=BASE + timedelta(hours=5)),
    ]
    resultado = evaluar_sin_aplazar(pausas)
    assert resultado.completed is True
    assert resultado.current == 3
    assert resultado.completed_at == BASE + timedelta(hours=2)
    assert resultado.details["pausas_validas"] == 3


def test_variedad_cuenta_tipos_distintos_solo_de_giros_validos():
    def de_ruleta(tipo, *, valido=True, ocurrida=BASE):
        return pausa(
            ocurrida=ocurrida, tipo=tipo, spin_id=uuid.uuid4(),
            spin_type=tipo if valido else None, spin_valid=valido,
        )

    mismos = [de_ruleta("ESTIRAMIENTO_RAPIDO"), de_ruleta("ESTIRAMIENTO_RAPIDO"),
              de_ruleta("ESTIRAMIENTO_RAPIDO")]
    assert evaluar_variedad_en_movimiento(mismos).completed is False

    pausas = [
        de_ruleta("ESTIRAMIENTO_RAPIDO"),
        de_ruleta("RESET_POSTURA", ocurrida=BASE + timedelta(hours=1)),
        de_ruleta("RESET_POSTURA", valido=False, ocurrida=BASE + timedelta(hours=2)),
        pausa(tipo="PAUSA_OCULAR", spin_id=None, ocurrida=BASE + timedelta(hours=3)),
        de_ruleta("PAUSA_OCULAR", ocurrida=BASE + timedelta(hours=4)),
    ]
    resultado = evaluar_variedad_en_movimiento(pausas)
    assert resultado.completed is True
    assert resultado.current == 3
    assert resultado.completed_at == BASE + timedelta(hours=4)
    assert resultado.details["tipos"] == ["ESTIRAMIENTO_RAPIDO", "PAUSA_OCULAR", "RESET_POSTURA"]


def test_objetivo_consciente_solo_acredita_dias_cerrados_y_suficiencia_verificada():
    inicio = datetime(2026, 10, 5, 0, 0, tzinfo=UTC)
    fin = inicio + timedelta(days=7)
    dias = []
    for offset in range(7):
        base = inicio + timedelta(days=offset)
        evidencia = DayEvidence(
            logical_day=base.date(),
            ends_at=base + timedelta(days=1),
            closed=True,
            day_verifiable=True,
            limit_configured=True,
            coverage_complete=True,
            usage_seconds=60,
            effective_limit_seconds=3600,
            received_intervention=offset == 4,
            ambiguous_intervention=False,
            completed_proposed_pause=offset == 4,
        )
        dias.append(evaluar_dia(evidencia))

    resultado = evaluar_objetivo_consciente(dias)
    assert resultado.completed is True
    assert resultado.current == 4
    assert resultado.completed_at == inicio + timedelta(days=4)
    assert resultado.historial_incompleto is False

    # Un día insuficiente no se acredita y se informa en details.
    insuficiente = DayState(date(2026, 10, 9), inicio + timedelta(days=5), "INSUFICIENTE")
    no_cumplido_1 = DayState(date(2026, 10, 10), inicio + timedelta(days=6), "NO_CUMPLIDO")
    no_cumplido_2 = DayState(date(2026, 10, 11), inicio + timedelta(days=7), "NO_CUMPLIDO")
    parcial = evaluar_objetivo_consciente(dias[:3] + [insuficiente, no_cumplido_1, no_cumplido_2])
    assert parcial.completed is False
    assert parcial.current == 3
    assert parcial.historial_incompleto is True
    assert "2026-10-09" in parcial.details["dias_sin_acreditar"]


@pytest.mark.parametrize(("cambios", "esperado"), [
    ({"usage_seconds": 3600}, "CUMPLIDO"),
    ({"usage_seconds": 3601}, "NO_CUMPLIDO"),
    ({"coverage_complete": False}, "INSUFICIENTE"),
    ({"limit_configured": False}, "INSUFICIENTE"),
    ({"received_intervention": True, "completed_proposed_pause": False}, "NO_CUMPLIDO"),
    ({"ambiguous_intervention": True, "completed_proposed_pause": False}, "INSUFICIENTE"),
    ({"ambiguous_intervention": True, "completed_proposed_pause": True}, "CUMPLIDO"),
    ({"closed": False}, "ABIERTO"),
])
def test_regla_diaria_rf33_cubre_limite_intervenciones_y_cobertura(cambios, esperado):
    base = dict(
        logical_day=DIA,
        ends_at=BASE + timedelta(days=1),
        closed=True,
        day_verifiable=True,
        limit_configured=True,
        coverage_complete=True,
        usage_seconds=60,
        effective_limit_seconds=3600,
        received_intervention=False,
        ambiguous_intervention=False,
        completed_proposed_pause=False,
    )
    assert evaluar_dia(DayEvidence(**(base | cambios))).status == esperado
