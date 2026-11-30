import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from conftest import run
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
