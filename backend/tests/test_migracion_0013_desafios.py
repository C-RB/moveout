"""Pruebas PostgreSQL de la migración de datos 0013 (DEC-045-018)."""
import os
import subprocess
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from conftest import ADMIN_URL

BACKEND = Path(__file__).resolve().parents[1]
PYTHON = BACKEND.parent / ".venv" / "bin" / "python"

DEFINICIONES = {
    "HIDRA_SCROLL": (
        "La Hidra del Scroll",
        "Superar 3 impulsos de uso durante la semana, uno en la mañana, uno en la tarde y "
        "uno en la noche. Un impulso se supera al completar una pausa vinculada a la "
        "intervención.",
        3,
    ),
    "SEMANA_EN_MOVIMIENTO": (
        "Semana en movimiento",
        "Completar 5 pausas activas durante la semana en al menos 3 días distintos.",
        5,
    ),
    "SIN_APLAZAR": (
        "Sin aplazar",
        "Completar 3 pausas propuestas por intervenciones que no se hayan aplazado.",
        3,
    ),
    "VARIEDAD_EN_MOVIMIENTO": (
        "Variedad en movimiento",
        "Completar durante la semana pausas de al menos 3 tipos distintos de la ruleta.",
        3,
    ),
    "OBJETIVO_CONSCIENTE": (
        "Objetivo consciente",
        "Cumplir el objetivo diario de bienestar en al menos 4 días de la semana.",
        4,
    ),
}


def _url_base(nombre: str) -> str:
    return ADMIN_URL.set(database=nombre).render_as_string(hide_password=False)


def _entorno(nombre: str) -> dict:
    entorno = dict(os.environ)
    entorno.update({
        "DATABASE_URL": _url_base(nombre),
        "JWT_SECRET": "secreto-solo-para-pruebas-de-32-bytes",
        "CURRENT_TERMS_VERSION": "prueba-vigente",
    })
    return entorno


def _alembic(nombre: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(PYTHON), "-m", "alembic", *args],
        cwd=BACKEND, env=_entorno(nombre), capture_output=True, text=True,
    )


@pytest.fixture
def base_0012():
    nombre = f"moveout_0013_{uuid.uuid4().hex[:12]}"
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as conexion:
        conexion.execute(text(f'CREATE DATABASE "{nombre}"'))
    try:
        resultado = _alembic(nombre, "upgrade", "0012")
        assert resultado.returncode == 0, resultado.stderr
        yield nombre
    finally:
        with admin.connect() as conexion:
            conexion.execute(text(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)'))
        admin.dispose()


def _ejecutar(database: str, sql: str, **valores):
    motor = create_engine(ADMIN_URL.set(database=database))
    try:
        with motor.begin() as conexion:
            return conexion.execute(text(sql), valores)
    finally:
        motor.dispose()


def test_0013_siembra_las_cinco_definiciones_y_conserva_datos_en_downgrade(base_0012):
    # Una fila coincidente preexistente se conserva sin sobrescribirla.
    nombre, condicion, meta = DEFINICIONES["SIN_APLAZAR"]
    _ejecutar(
        base_0012,
        """INSERT INTO definicion_desafio (codigo_desafio, nombre, condicion, meta)
           VALUES ('SIN_APLAZAR', :nombre, :condicion, :meta)""",
        nombre=nombre, condicion=condicion, meta=meta,
    )

    upgrade = _alembic(base_0012, "upgrade", "0013")
    assert upgrade.returncode == 0, upgrade.stderr

    motor = create_engine(ADMIN_URL.set(database=base_0012))
    try:
        with motor.connect() as conexion:
            filas = {
                fila[0]: (fila[1], fila[2], fila[3])
                for fila in conexion.execute(text(
                    "SELECT codigo_desafio, nombre, condicion, meta FROM definicion_desafio"
                ))
            }
        assert filas == DEFINICIONES

        usuario = uuid.uuid4()
        asignacion = uuid.uuid4()
        with motor.begin() as conexion:
            conexion.execute(
                text("INSERT INTO usuario (usuario_id, email, password_hash) VALUES (:u, :e, 'x')"),
                {"u": usuario, "e": f"{usuario}@example.com"},
            )
            conexion.execute(
                text(
                    """INSERT INTO desafio_semanal (desafio_semanal_id, usuario_id, codigo_desafio,
                           semana_inicio, avance_actual, completado, fecha_completado)
                       VALUES (:id, :u, 'HIDRA_SCROLL', '2026-10-05', 2, false, NULL)"""
                ),
                {"id": asignacion, "u": usuario},
            )
    finally:
        motor.dispose()

    downgrade = _alembic(base_0012, "downgrade", "0012")
    assert downgrade.returncode == 0, downgrade.stderr
    motor = create_engine(ADMIN_URL.set(database=base_0012))
    try:
        with motor.connect() as conexion:
            revision = conexion.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert revision == "0012"
            assert conexion.execute(text("SELECT count(*) FROM definicion_desafio")).scalar_one() == 5
            fila = conexion.execute(
                text(
                    """SELECT codigo_desafio, avance_actual, completado
                         FROM desafio_semanal WHERE desafio_semanal_id = :id"""
                ),
                {"id": asignacion},
            ).one()
            assert tuple(fila) == ("HIDRA_SCROLL", 2, False)
    finally:
        motor.dispose()

    reupgrade = _alembic(base_0012, "upgrade", "head")
    assert reupgrade.returncode == 0, reupgrade.stderr
    motor = create_engine(ADMIN_URL.set(database=base_0012))
    try:
        with motor.connect() as conexion:
            assert conexion.execute(text("SELECT count(*) FROM definicion_desafio")).scalar_one() == 5
            assert conexion.execute(
                text("SELECT avance_actual FROM desafio_semanal WHERE desafio_semanal_id = :id"),
                {"id": asignacion},
            ).scalar_one() == 2
    finally:
        motor.dispose()


def test_0013_revierte_enteramente_si_una_definicion_diverge(base_0012):
    _ejecutar(
        base_0012,
        """INSERT INTO definicion_desafio (codigo_desafio, nombre, condicion, meta)
           VALUES ('HIDRA_SCROLL', 'Otro nombre', 'Otra condición', 3)""",
    )

    resultado = _alembic(base_0012, "upgrade", "0013")

    assert resultado.returncode != 0
    assert "HIDRA_SCROLL" in resultado.stderr
    motor = create_engine(ADMIN_URL.set(database=base_0012))
    try:
        with motor.connect() as conexion:
            assert conexion.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0012"
            assert conexion.execute(text("SELECT count(*) FROM definicion_desafio")).scalar_one() == 1
    finally:
        motor.dispose()
