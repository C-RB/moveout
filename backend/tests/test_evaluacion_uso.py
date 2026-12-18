import uuid
from datetime import UTC, datetime, timedelta
from fractions import Fraction

import pytest

from app.modules.usage.domain.entities import EventoUso
from app.modules.usage.domain.evaluacion import (
    atribuir,
    inicio_ventana,
    uso_en_intervalo,
    uso_en_intervalo_general,
    uso_sesion_larga,
)

INICIO = datetime(2026, 10, 9, tzinfo=UTC)


def sesion(inicio, fin, uso):
    desde, hasta = (INICIO + timedelta(seconds=s) for s in (inicio, fin))
    return EventoUso(uuid.uuid4(), hasta, "com.app.ejemplo", desde, hasta, uso, 1, 1, None)


def sesion_en_app(inicio, fin, uso, app):
    desde, hasta = (INICIO + timedelta(seconds=s) for s in (inicio, fin))
    return EventoUso(uuid.uuid4(), hasta, app, desde, hasta, uso, 1, 1, None)


def test_atribucion_en_microsegundos_conserva_el_total_sin_redondear():
    evento = sesion(0, 3, 1)
    frontera = INICIO + timedelta(microseconds=1_000_001)
    primero = atribuir(evento, INICIO, frontera)
    segundo = atribuir(evento, frontera, evento.session_ended_at)
    assert primero == Fraction(1_000_001, 3_000_000)
    assert primero + segundo == 1
    assert atribuir(evento, evento.session_ended_at, evento.session_ended_at) == 0


@pytest.mark.parametrize(("descanso", "minimo", "total"), [(299, 5, 800), (300, 5, 400), (301, 5, 400), (0, 0, 400)])
def test_reinicio_de_sesion_larga(descanso, minimo, total):
    primera, segunda = sesion(0, 400, 400), sesion(400 + descanso, 800 + descanso, 400)
    assert uso_sesion_larga(segunda, [primera, segunda], minimo) == (total, False)


def test_overlap_usa_cota_inferior_sin_sumar_dos_veces():
    primera, segunda = sesion(0, 90, 90), sesion(30, 130, 80)
    assert uso_en_intervalo([primera, segunda], INICIO, segunda.occurred_at) == (110, True)


@pytest.mark.parametrize(("restricciones", "minimo"), [
    ([(0, 40, 40), (50, 90, 40)], 80),
    ([(0, 40, 40), (20, 60, 40)], 60),
    ([(0, 25, 25), (20, 45, 25), (40, 65, 25)], 65),
    ([(0, 40, 40), (0, 40, 40)], 40),
    ([(0, 60, 60), (20, 40, 20)], 60),
    ([(0, 40, 20), (20, 60, 20)], 20),
    ([(0, 40, 30), (30, 70, 30)], 50),
    ([(0, 30, 30), (30, 60, 30)], 60),
    ([(0, 0, 0)], 0),
    ([(0, 8, 6), (2, 5, 1), (3, 6, 3), (5, 9, 3)], 6),
])
def test_minimo_demostrable_independiente_del_orden(restricciones, minimo):
    from itertools import permutations

    for orden in permutations([sesion(*r) for r in restricciones]):
        total, _ = uso_en_intervalo(orden, INICIO, INICIO + timedelta(seconds=90))
        assert total == minimo


def test_minimo_con_prorrateo_exacto_en_intervalos_complementarios():
    eventos = [sesion(0, 3, 3), sesion(2, 5, 1)]
    fin = INICIO + timedelta(seconds=5)
    corte = INICIO + timedelta(seconds=3, microseconds=1)
    entero = uso_en_intervalo(eventos, INICIO, fin)[0]
    primero = uso_en_intervalo(eventos, INICIO, corte)[0]
    segundo = uso_en_intervalo(eventos, corte, fin)[0]
    assert entero == 3
    assert primero == 3
    assert segundo == Fraction(1_999_999, 3_000_000)
    assert primero + segundo > entero


def test_cobertura_voraz_contra_oraculo_exhaustivo():
    from itertools import combinations_with_replacement

    ancho = 4
    restricciones = [(i, f, u) for i in range(ancho) for f in range(i + 1, ancho + 1) for u in range(1, f - i + 1)]
    sesiones = {r: sesion(*r) for r in restricciones}
    mascaras = {r: sum(1 << p for p in range(r[0], r[1])) for r in restricciones}
    ocupaciones = sorted(range(1 << ancho), key=int.bit_count)
    fin = INICIO + timedelta(seconds=ancho)
    for conjunto in combinations_with_replacement(restricciones, 3):
        minimo = next(p.bit_count() for p in ocupaciones
                      if all((p & mascaras[r]).bit_count() >= r[2] for r in conjunto))
        assert uso_en_intervalo((sesiones[r] for r in conjunto), INICIO, fin)[0] == minimo, conjunto


def _comparar_vias(restricciones, desde_off=0, hasta_off=90):
    """Compara vía rápida (`uso_en_intervalo`) contra la vía general de referencia."""
    desde = INICIO + timedelta(seconds=desde_off)
    hasta = INICIO + timedelta(seconds=hasta_off)
    eventos = [sesion(*r) for r in restricciones]
    return uso_en_intervalo(eventos, desde, hasta), uso_en_intervalo_general(eventos, desde, hasta)


@pytest.mark.parametrize(("restricciones", "desde_off", "hasta_off"), [
    # Casos con todas las sesiones completamente utilizadas (uso == duración).
    ([(0, 40, 40), (50, 90, 40)], 0, 90),           # disjuntas
    ([(0, 30, 30), (30, 60, 30)], 0, 90),           # contiguas
    ([(0, 40, 40), (20, 60, 40)], 0, 90),           # solapamiento parcial
    ([(0, 40, 40), (0, 40, 40)], 0, 90),            # idénticos
    ([(0, 60, 60), (20, 40, 20)], 0, 90),           # contenidos
    ([(0, 25, 25), (20, 45, 25), (40, 65, 25)], 0, 90),  # cadena transitiva
    ([(0, 40, 40), (40, 80, 40), (40, 80, 40)], 0, 90),  # extremos iguales
    ([(10, 10, 0), (20, 40, 20)], 0, 90),           # duración cero sin uso
    ([(10, 10, 5), (20, 40,20)], 0, 90),            # duración cero con uso (degenerada)
    ([(0, 40, 40), (20, 60, 40)], 5, 55),           # recorte por ventana
    ([(0, 40, 40), (20, 60, 40)], 30, 90),          # recorte por ventana (corta inicio)
    ([(0, 40, 40), (20, 60, 40)], 0, 35),           # recorte por ventana (corta fin)
])
def test_via_rapida_equivale_a_via_general_en_sesiones_completas(restricciones, desde_off, hasta_off):
    rapida, general = _comparar_vias(restricciones, desde_off, hasta_off)
    assert rapida == general


def test_via_rapida_equivale_a_via_general_en_orden_arbitrario():
    from itertools import permutations

    restricciones = [(0, 25, 25), (20, 45, 25), (40, 65, 25), (50, 70, 20)]
    hasta = INICIO + timedelta(seconds=90)
    for orden in permutations(restricciones):
        eventos = [sesion(*r) for r in orden]
        assert uso_en_intervalo(eventos, INICIO, hasta) == uso_en_intervalo_general(eventos, INICIO, hasta)


def test_via_rapida_equivale_en_fronteras_de_microsegundos():
    desde = INICIO + timedelta(microseconds=1)
    hasta = INICIO + timedelta(microseconds=3_000_000)

    def sesion_us(inicio_us, fin_us, uso):
        ini = INICIO + timedelta(microseconds=inicio_us)
        fin = INICIO + timedelta(microseconds=fin_us)
        return EventoUso(uuid.uuid4(), fin, "com.app.ejemplo", ini, fin, uso, 1, 1, None)

    eventos = [sesion_us(0, 3_000_000, 3), sesion_us(2_000_000, 5_000_000, 3)]
    assert uso_en_intervalo(eventos, desde, hasta) == uso_en_intervalo_general(eventos, desde, hasta)
    # Unión de [1 µs, 3 s) y [2 s, 3 s) = [1 µs, 3 s) => 2_999_999 µs exactos.
    assert uso_en_intervalo(eventos, desde, hasta)[0] == Fraction(2_999_999, 1_000_000)


def test_via_rapida_equivale_con_corte_temporal_de_ventana():
    fin = INICIO + timedelta(seconds=90)
    desde = inicio_ventana(fin, 2)  # INICIO - 30 s: corta la sesión que empieza antes.
    eventos = [sesion(-40, 20, 60), sesion(10, 50, 40)]
    assert uso_en_intervalo(eventos, desde, fin) == uso_en_intervalo_general(eventos, desde, fin)
    # Unión de [desde, 20 s) ∪ [10 s, 50 s) = [desde, 50 s) => 80 s.
    assert uso_en_intervalo(eventos, desde, fin)[0] == 80


def test_via_rapida_equivale_en_frontera_de_dia_logico():
    # `desde` es un límite de día lógico; una sesión completa lo cruza por la izquierda.
    dia = INICIO - timedelta(hours=3)
    hasta = INICIO + timedelta(seconds=90)
    eventos = [
        sesion(-4 * 3600, 30, 4 * 3600 + 30),  # completa, cruza el inicio del día
        sesion(0, 40, 40),                     # completa, dentro del día
    ]
    rapida = uso_en_intervalo(eventos, dia, hasta)
    general = uso_en_intervalo_general(eventos, dia, hasta)
    assert rapida == general
    # Unión: [dia, 30 s] ∪ [INICIO, INICIO + 40 s] = [dia, INICIO + 40 s] => 3 h + 40 s.
    assert rapida[0] == 3 * 3600 + 40


def test_via_rapida_coincide_con_oraculo_de_union_en_sesiones_completas():
    from itertools import combinations

    ancho = 5
    completas = [(i, f, f - i) for i in range(ancho) for f in range(i + 1, ancho + 1)]
    sesiones = {r: sesion(*r) for r in completas}
    fin = INICIO + timedelta(seconds=ancho)
    for tamano in (1, 2, 3, 4):
        for conjunto in combinations(completas, tamano):
            mascara = 0
            for i, f, _ in conjunto:
                mascara |= ((1 << f) - 1) ^ ((1 << i) - 1)  # bits [i, f)
            union = mascara.bit_count()
            rapida = uso_en_intervalo((sesiones[r] for r in conjunto), INICIO, fin)
            general = uso_en_intervalo_general((sesiones[r] for r in conjunto), INICIO, fin)
            assert rapida[0] == union, conjunto
            assert general[0] == union, conjunto
            assert rapida[1] == general[1], conjunto


@pytest.mark.parametrize(("restricciones", "minimo"), [
    ([(0, 40, 40), (20, 60, 20)], 40),   # completa + parcial dentro de la completa
    ([(0, 40, 40), (30, 70, 30)], 60),   # completa + parcial que se extiende
    ([(0, 40, 40), (0, 40, 20)], 40),    # idéntica completa y parcial
    ([(0, 40, 20), (20, 60, 20)], 20),   # ambas parciales (H04)
    ([(0, 40, 30), (30, 70, 30)], 50),   # ambas parciales (H04)
])
def test_restricciones_mixtas_conservan_la_via_general(restricciones, minimo):
    desde = INICIO
    hasta = INICIO + timedelta(seconds=90)
    eventos = [sesion(*r) for r in restricciones]
    assert uso_en_intervalo(eventos, desde, hasta) == uso_en_intervalo_general(eventos, desde, hasta)
    assert uso_en_intervalo(eventos, desde, hasta)[0] == minimo


def test_aislamiento_por_aplicacion_al_evaluar_listas_separadas():
    # La atribución es por aplicación: el llamador pasa solo los eventos de una app.
    app_a = [sesion_en_app(0, 40, 40, "com.app.a"), sesion_en_app(20, 60, 40, "com.app.a")]
    app_b = [sesion_en_app(0, 30, 30, "com.app.b"), sesion_en_app(60, 90, 30, "com.app.b")]
    fin = INICIO + timedelta(seconds=90)
    assert uso_en_intervalo(app_a, INICIO, fin) == (60, True)
    assert uso_en_intervalo(app_b, INICIO, fin) == (60, False)
    # Idénticos intervalos en apps distintas producen el mismo resultado (la app no se usa en la evaluación).
    replica = [sesion_en_app(0, 40, 40, "com.app.otra"), sesion_en_app(20, 60, 40, "com.app.otra")]
    assert uso_en_intervalo(replica, INICIO, fin) == (60, True)
