from datetime import date, datetime, time, timedelta, timezone

import pytest

from app.shared.logical_day import calcular_dia_logico, dia_logico_de_fecha

SANTIAGO = "America/Santiago"
MEDIANOCHE = time(0, 0)


def utc(texto: str) -> datetime:
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


def test_calcula_el_dia_con_reinicio_a_medianoche_como_en_el_contrato():
    dia = calcular_dia_logico(utc("2026-10-09T15:00:00Z"), SANTIAGO, MEDIANOCHE)

    assert dia.logical_day == date(2026, 10, 9)
    assert dia.starts_at == utc("2026-10-09T03:00:00Z")
    assert dia.ends_at == utc("2026-10-10T03:00:00Z")
    assert (dia.time_zone, dia.reset_time) == (SANTIAGO, MEDIANOCHE)


def test_antes_del_reinicio_sigue_corriendo_el_dia_anterior():
    reinicio = time(4, 0)

    antes = calcular_dia_logico(utc("2026-10-10T06:59:59Z"), SANTIAGO, reinicio)  # 03:59:59 local
    justo = calcular_dia_logico(utc("2026-10-10T07:00:00Z"), SANTIAGO, reinicio)  # 04:00 local

    assert antes.logical_day == date(2026, 10, 9)
    assert antes.ends_at == utc("2026-10-10T07:00:00Z")
    assert justo.logical_day == date(2026, 10, 10)
    assert justo.starts_at == utc("2026-10-10T07:00:00Z")


def test_el_inicio_es_inclusivo_y_el_fin_exclusivo():
    dia = calcular_dia_logico(utc("2026-10-09T03:00:00Z"), SANTIAGO, MEDIANOCHE)

    assert dia.logical_day == date(2026, 10, 9)
    assert calcular_dia_logico(dia.ends_at, SANTIAGO, MEDIANOCHE).logical_day == date(2026, 10, 10)


def test_el_dia_en_que_se_atrasa_el_reloj_dura_25_horas():
    # 2026-04-04 a las 24:00 (-03) el reloj vuelve a las 23:00 (-04).
    dia = dia_logico_de_fecha(date(2026, 4, 4), SANTIAGO, MEDIANOCHE)

    assert dia.starts_at == utc("2026-04-04T03:00:00Z")
    assert dia.ends_at == utc("2026-04-05T04:00:00Z")
    assert dia.ends_at - dia.starts_at == timedelta(hours=25)


def test_un_reinicio_en_la_hora_repetida_usa_su_primera_ocurrencia():
    # 23:30 del 2026-04-04 ocurre dos veces: a las 02:30Z (-03) y a las 03:30Z (-04).
    dia = dia_logico_de_fecha(date(2026, 4, 4), SANTIAGO, time(23, 30))

    assert dia.starts_at == utc("2026-04-05T02:30:00Z")
    assert calcular_dia_logico(utc("2026-04-05T03:30:00Z"), SANTIAGO, time(23, 30)) == dia


def test_el_dia_en_que_se_adelanta_el_reloj_dura_23_horas():
    # 2026-09-06 a las 00:00 (-04) el reloj salta a la 01:00 (-03): la medianoche no existe.
    dia = dia_logico_de_fecha(date(2026, 9, 6), SANTIAGO, MEDIANOCHE)

    assert dia.starts_at == utc("2026-09-06T04:00:00Z")
    assert dia.ends_at == utc("2026-09-07T03:00:00Z")
    assert dia.ends_at - dia.starts_at == timedelta(hours=23)
    assert dia_logico_de_fecha(date(2026, 9, 5), SANTIAGO, MEDIANOCHE).ends_at == dia.starts_at


def test_un_reinicio_en_la_hora_inexistente_se_corre_lo_que_dura_el_salto():
    # Igual que java.time: 00:30 no existe ese día y pasa a 01:30 (-03).
    dia = dia_logico_de_fecha(date(2026, 9, 6), SANTIAGO, time(0, 30))

    assert dia.starts_at == utc("2026-09-06T04:30:00Z")
    assert calcular_dia_logico(utc("2026-09-06T04:29:59Z"), SANTIAGO, time(0, 30)).logical_day == date(
        2026, 9, 5
    )


@pytest.mark.parametrize("reinicio", [time(0, 0), time(0, 30), time(4, 0), time(23, 30)])
def test_los_dias_son_contiguos_y_contienen_su_instante_durante_todo_el_anio(reinicio):
    instante = utc("2026-01-01T00:00:00Z")
    anterior = None
    while instante.year == 2026:
        dia = calcular_dia_logico(instante, SANTIAGO, reinicio)

        assert dia.starts_at <= instante < dia.ends_at
        if anterior is not None and dia != anterior:
            assert dia.starts_at == anterior.ends_at
            assert dia.logical_day == anterior.logical_day + timedelta(days=1)
        anterior = dia
        instante += timedelta(minutes=30)


def test_respeta_la_zona_horaria_del_usuario():
    instante = utc("2026-10-09T02:00:00Z")

    assert calcular_dia_logico(instante, SANTIAGO, MEDIANOCHE).logical_day == date(2026, 10, 8)
    assert calcular_dia_logico(instante, "UTC", MEDIANOCHE).logical_day == date(2026, 10, 9)


def test_acepta_instantes_en_otra_zona_y_devuelve_las_fronteras_en_utc():
    instante = datetime(2026, 10, 9, 12, 0, tzinfo=timezone(timedelta(hours=-3)))

    dia = calcular_dia_logico(instante, SANTIAGO, MEDIANOCHE)

    assert dia.logical_day == date(2026, 10, 9)
    assert dia.starts_at.utcoffset() == timedelta(0)


def test_rechaza_un_instante_sin_zona_horaria():
    with pytest.raises(ValueError):
        calcular_dia_logico(datetime(2026, 10, 9, 12, 0), SANTIAGO, MEDIANOCHE)
