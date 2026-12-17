from collections import Counter

import pytest

from app.modules.roulette.domain.draw import (
    ACTIVITY,
    DRAW_SIZE,
    PAUSE_TYPES,
    PRIZE_PROBABILITY,
    TIME_PRIZE,
    draw,
)


def test_los_300_valores_respetan_la_distribucion_del_contrato():
    results = Counter(
        (result.outcome, result.pause_type) for result in (draw(1, value) for value in range(DRAW_SIZE))
    )

    assert results[(TIME_PRIZE, None)] == 6
    assert {pause_type: results[(ACTIVITY, pause_type)] for pause_type in PAUSE_TYPES} == dict.fromkeys(
        PAUSE_TYPES, 49
    )
    assert sum(results.values()) == DRAW_SIZE


def test_la_probabilidad_del_premio_es_fija_en_2_por_ciento():
    assert PRIZE_PROBABILITY == 0.02


def test_los_tipos_de_pausa_son_los_del_catalogo():
    assert set(PAUSE_TYPES) == {
        "ESTIRAMIENTO_RAPIDO", "RESET_POSTURA", "PAUSA_OCULAR",
        "CAMINAR_UNOS_PASOS", "BAJO_IMPACTO", "EJERCICIOS_CORTOS",
    }


@pytest.mark.parametrize("index", [1, 2, 3])
def test_la_distribucion_no_cambia_con_el_indice(index):
    assert [draw(index, value).outcome for value in range(DRAW_SIZE)] == [
        draw(1, value).outcome for value in range(DRAW_SIZE)
    ]


@pytest.mark.parametrize("index, multiplier, minutes", [(1, 1, 5), (2, 1, 5), (3, 2, 10)])
def test_el_tercer_giro_duplica_el_premio(index, multiplier, minutes):
    result = draw(index, 0)

    assert (result.index, result.multiplier, result.outcome, result.minutes) == (index, multiplier, TIME_PRIZE, minutes)
    assert result.pause_type is None


def test_una_actividad_trae_su_tipo_de_pausa_y_no_minutos():
    first, last = draw(3, 6), draw(3, DRAW_SIZE - 1)

    assert (first.outcome, first.pause_type, first.minutes, first.multiplier) == (ACTIVITY, PAUSE_TYPES[0], None, 2)
    assert (last.pause_type, draw(3, 54).pause_type, draw(3, 55).pause_type) == (
        PAUSE_TYPES[-1], PAUSE_TYPES[0], PAUSE_TYPES[1]
    )


@pytest.mark.parametrize("index, value", [(0, 0), (4, 0), (1, -1), (1, DRAW_SIZE)])
def test_rechaza_indices_y_valores_fuera_de_rango(index, value):
    with pytest.raises(ValueError):
        draw(index, value)
