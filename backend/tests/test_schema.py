import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from conftest import create_user, run
from app.shared.database import engine

PAUSE_TYPES = {
    "ESTIRAMIENTO_RAPIDO", "RESET_POSTURA", "PAUSA_OCULAR",
    "CAMINAR_UNOS_PASOS", "BAJO_IMPACTO", "EJERCICIOS_CORTOS",
}


def column(statement: str) -> set:
    with engine.connect() as connection:
        return set(connection.scalars(text(statement)))


def test_los_tipos_de_pausa_son_los_del_contrato():
    assert column("SELECT tipo_pausa FROM tipo_pausa") == PAUSE_TYPES


def test_la_pausa_guarda_su_id_local_y_la_version_de_configuracion():
    columns = column("SELECT column_name FROM information_schema.columns WHERE table_name = 'pausa'")

    assert {"pausa_local_id", "version_configuracion"} <= columns


def test_los_estados_de_intervencion_son_los_del_contrato():
    definition = column(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = 'intervencion_estado_valido'"
    ).pop()

    assert "'PAUSE_COMPLETED'" in definition
    assert "'LIMITED'" in definition
    assert "APP_LIMITED" not in definition


def test_un_ejercicio_no_se_publica_sin_dos_revisores():
    with pytest.raises(DBAPIError, match="2 revisores"):
        run(
            """INSERT INTO ejercicio (nombre, categoria, dificultad, series, repeticiones,
                   segundos_por_repeticion, espacio_requerido, referencia_fuente, publicado)
               VALUES ('Sin revisión', 'ESTIRAMIENTO', 1, 1, 5, 4, 'Libre', 'Fuente', true)"""
        )


def insertar_regla(tipo: str, **parametros):
    columnas = ", ".join(["usuario_id", "tipo_regla", *parametros])
    valores = ", ".join([":usuario", ":tipo", *(f":{nombre}" for nombre in parametros)])
    run(
        f"INSERT INTO regla (regla_id, {columnas}) VALUES (gen_random_uuid(), {valores})",
        usuario=create_user(), tipo=tipo, **parametros,
    )


def test_la_regla_guarda_los_parametros_del_contrato():
    columns = column("SELECT column_name FROM information_schema.columns WHERE table_name = 'regla'")

    assert {"minutos_maximos", "minutos_descanso", "minutos_uso_maximo", "minutos_ventana"} <= columns
    assert "ventana_horas" not in columns


@pytest.mark.parametrize("tipo, parametros", [
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": 5}),
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": 0}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20, "minutos_ventana": 90}),
])
def test_acepta_reglas_con_los_parametros_de_su_tipo(tipo, parametros):
    insertar_regla(tipo, **parametros)

    assert column("SELECT tipo_regla FROM regla") == {tipo}


@pytest.mark.parametrize("tipo, parametros", [
    ("LONG_SESSION", {"minutos_maximos": 0, "minutos_descanso": 5}),
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": -1}),
    ("LONG_SESSION", {"minutos_maximos": 30}),
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": 5, "minutos_ventana": 60}),
    ("LONG_SESSION", {"minutos_maximos": 30, "minutos_descanso": 5, "minutos_uso_maximo": 20}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 0, "minutos_ventana": 60}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20, "minutos_ventana": 0}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20, "minutos_ventana": 60, "minutos_maximos": 30}),
    ("FREQUENT_USE", {"minutos_uso_maximo": 20, "minutos_ventana": 60, "minutos_descanso": 5}),
])
def test_rechaza_reglas_con_parametros_faltantes_invalidos_o_de_otro_tipo(tipo, parametros):
    with pytest.raises(DBAPIError, match="regla_parametros_por_tipo"):
        insertar_regla(tipo, **parametros)
