from datetime import UTC, date, datetime, timedelta

from app.modules.gamification.domain.challenges import DayState
from app.modules.gamification.domain.progress import EstadoRacha, calcular_racha

INICIO = datetime(2026, 10, 1, tzinfo=UTC)
DIA = date(2026, 10, 1)


def estados(*statuses: str, inicio: date = DIA) -> list[DayState]:
    return [
        DayState(
            logical_day=inicio + timedelta(days=indice),
            ends_at=INICIO + timedelta(days=indice + 1),
            status=status,
        )
        for indice, status in enumerate(statuses)
    ]


def test_sin_dias_evaluados_inicia_en_cero_y_sin_perdon():
    assert calcular_racha([]) == EstadoRacha(0, 0, False, 0)


def test_siete_dias_cumplidos_otorgan_perdon_y_el_contador_puede_superar_siete():
    sexto = calcular_racha(estados(*(["CUMPLIDO"] * 6)))
    assert sexto == EstadoRacha(6, 6, False, 6)

    septimo = calcular_racha(estados(*(["CUMPLIDO"] * 7)))
    assert septimo == EstadoRacha(7, 7, True, 7)

    octavo = calcular_racha(estados(*(["CUMPLIDO"] * 8)))
    assert octavo == EstadoRacha(8, 8, True, 8)


def test_el_primer_incumplimiento_consume_el_perdon_sin_sumar_el_dia_ni_reiniciar_racha():
    resultado = calcular_racha(estados(*(["CUMPLIDO"] * 7), "NO_CUMPLIDO"))
    assert resultado == EstadoRacha(7, 7, False, 0)

    siguiente_cumplido = calcular_racha(
        estados(*(["CUMPLIDO"] * 7), "NO_CUMPLIDO", "CUMPLIDO")
    )
    assert siguiente_cumplido == EstadoRacha(8, 8, False, 1)


def test_segundo_incumplimiento_consecutivo_reinicia_racha_y_conserva_mejor_racha():
    resultado = calcular_racha(
        estados(*(["CUMPLIDO"] * 7), "NO_CUMPLIDO", "NO_CUMPLIDO")
    )
    assert resultado == EstadoRacha(0, 7, False, 0)


def test_incumplimiento_sin_perdon_reinicia_racha_y_conserva_mejor_racha():
    resultado = calcular_racha(estados("CUMPLIDO", "CUMPLIDO", "NO_CUMPLIDO", "CUMPLIDO"))
    assert resultado == EstadoRacha(1, 2, False, 1)


def test_perdon_se_recupera_exactamente_al_septimo_dia_consecutivo_cumplido():
    prefijo = ["CUMPLIDO"] * 7 + ["NO_CUMPLIDO"]
    seis = calcular_racha(estados(*prefijo, *(["CUMPLIDO"] * 6)))
    assert seis == EstadoRacha(13, 13, False, 6)

    siete = calcular_racha(estados(*prefijo, *(["CUMPLIDO"] * 7)))
    assert siete == EstadoRacha(14, 14, True, 7)

    ocho = calcular_racha(estados(*prefijo, *(["CUMPLIDO"] * 8)))
    assert ocho == EstadoRacha(15, 15, True, 8)


def test_un_dia_insuficiente_corta_continuidad_y_disponibilidad_sin_borrar_mejor_racha():
    resultado = calcular_racha(
        estados(*(["CUMPLIDO"] * 7), "INSUFICIENTE", "CUMPLIDO")
    )
    assert resultado == EstadoRacha(1, 7, False, 1)

    posterior = calcular_racha(
        estados(*(["CUMPLIDO"] * 7), "INSUFICIENTE", *(["CUMPLIDO"] * 7))
    )
    assert posterior == EstadoRacha(7, 7, True, 7)


def test_el_mejor_tramo_previo_a_un_hueco_se_conserva_y_posterior_puede_superarlo():
    resultado = calcular_racha(
        estados(*(["CUMPLIDO"] * 3), "INSUFICIENTE", *(["CUMPLIDO"] * 5))
    )
    assert resultado == EstadoRacha(5, 5, False, 5)

    resultado = calcular_racha(
        estados(*(["CUMPLIDO"] * 5), "INSUFICIENTE", *(["CUMPLIDO"] * 3))
    )
    assert resultado == EstadoRacha(3, 5, False, 3)


def test_un_dia_abierto_no_modifica_el_calculo():
    resultado = calcular_racha(estados("CUMPLIDO", "ABIERTO", "CUMPLIDO"))
    assert resultado == EstadoRacha(2, 2, False, 2)
