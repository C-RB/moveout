"""Pruebas de downgrade de la migración 0012 (hallazgo H09).

Verifica que el downgrade rechaza de forma atómica cuando las marcas de vigencia
(``limite_diario.configuracion_vigente_desde`` y ``configuracion.zona_vigente_desde``)
contienen evidencia que se perdería al volver al esquema anterior.

Cada prueba usa una base descartable propia (nunca ``moveout_test`` ni ``moveout``) que
se migra a ``0012``, se siembra, se intenta degradar y se descarta al final.
"""

import os
import subprocess
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import psycopg
import pytest

BACKEND = Path(__file__).resolve().parents[1]
PYTHON = BACKEND.parent / ".venv" / "bin" / "python"
ADMIN_DSN = "postgresql://moveout:cambiar_esto@127.0.0.1:5436/moveout"

# Instante coherente con los datos sembrados: marca de vigencia en 2026-10-08T00:00:00Z
# y evento de uso de 60 s en 2026-10-09T15:00:00Z (posterior a la vigencia).
MARCA = datetime(2026, 10, 8, 0, 0, tzinfo=timezone.utc)
INICIO_EVENTO = datetime(2026, 10, 9, 15, 0, tzinfo=timezone.utc)


def _url(nombre: str) -> str:
    return f"postgresql://moveout:cambiar_esto@127.0.0.1:5436/{nombre}"


def _entorno(nombre: str) -> dict:
    env = dict(os.environ)
    env.update({
        "DATABASE_URL": f"postgresql+psycopg://moveout:cambiar_esto@127.0.0.1:5436/{nombre}",
        "JWT_SECRET": "secreto-solo-para-pruebas-de-32-bytes",
        "CURRENT_TERMS_VERSION": "prueba-vigente",
    })
    return env


def _alembic(nombre: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(PYTHON), "-m", "alembic", *args],
        cwd=BACKEND, env=_entorno(nombre), capture_output=True, text=True,
    )


@pytest.fixture
def base():
    """Crea una base descartable migrada a 0012 y la descarta al terminar."""
    nombre = f"moveout_0012_downgrade_{uuid.uuid4().hex[:12]}"
    admin = psycopg.connect(ADMIN_DSN, autocommit=True)
    try:
        admin.execute(f'CREATE DATABASE "{nombre}"')
    finally:
        admin.close()
    try:
        resultado = _alembic(nombre, "upgrade", "0012")
        assert resultado.returncode == 0, resultado.stderr
        yield nombre
    finally:
        admin = psycopg.connect(ADMIN_DSN, autocommit=True)
        try:
            admin.execute(f'DROP DATABASE IF EXISTS "{nombre}" WITH (FORCE)')
        finally:
            admin.close()


def _conectar(nombre: str):
    return psycopg.connect(_url(nombre), autocommit=True)


def _crear_usuario(conn, uid: uuid.UUID | None = None) -> uuid.UUID:
    uid = uid or uuid.uuid4()
    conn.execute(
        "INSERT INTO usuario (usuario_id, email, password_hash) VALUES (%s, %s, 'x')",
        (uid, f"{uid}@example.com"),
    )
    return uid


def _sembrar_limite(conn, uid, *, marca=None, minutos=1):
    conn.execute(
        """INSERT INTO limite_diario (usuario_id, minutos_base, fecha_actualizacion,
                                      configuracion_vigente_desde)
           VALUES (%s, %s, '2026-10-08T00:00:00Z', %s)""",
        (uid, minutos, marca),
    )
    conn.execute(
        "INSERT INTO limite_diario_app (usuario_id, paquete_app) VALUES (%s, 'com.app.ejemplo')",
        (uid,),
    )


def _sembrar_configuracion(conn, uid, *, zona="America/Santiago", marca=None):
    conn.execute(
        """INSERT INTO configuracion (usuario_id, zona_horaria, fecha_actualizacion,
                                      zona_vigente_desde)
           VALUES (%s, %s, '2026-10-08T00:00:00Z', %s)""",
        (uid, zona, marca),
    )


def _sembrar_evento(conn, uid, *, version=1, segundos=60, reconciliacion=None):
    conn.execute(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion,
                                   fin_sesion, fecha_ocurrencia, segundos_uso, aperturas,
                                   version_configuracion, reconciliacion)
           VALUES (gen_random_uuid(), %s, 'com.app.ejemplo', '2026-10-09T14:00:00Z',
                   '2026-10-09T14:01:00Z', '2026-10-09T14:01:00Z', %s, 1, %s, %s)""",
        (uid, segundos, version, reconciliacion),
    )


def _sembrar_regla_frecuente(conn, uid):
    conn.execute(
        """INSERT INTO regla (regla_id, usuario_id, tipo_regla, habilitada,
                              minutos_uso_maximo, minutos_ventana)
           VALUES (gen_random_uuid(), %s, 'FREQUENT_USE', true, 20, 60)""",
        (uid,),
    )


def _revision(nombre: str) -> str:
    with _conectar(nombre) as conn:
        return conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]


def _existe_columna(nombre: str, tabla: str, columna: str) -> bool:
    with _conectar(nombre) as conn:
        return conn.execute(
            """SELECT count(*) FROM information_schema.columns
               WHERE table_schema = 'public' AND table_name = %s AND column_name = %s""",
            (tabla, columna),
        ).fetchone()[0] == 1


def _marca_limite(nombre: str, uid):
    with _conectar(nombre) as conn:
        return conn.execute(
            "SELECT configuracion_vigente_desde FROM limite_diario WHERE usuario_id = %s", (uid,)
        ).fetchone()[0]


def _marca_zona(nombre: str, uid):
    with _conectar(nombre) as conn:
        return conn.execute(
            "SELECT zona_vigente_desde FROM configuracion WHERE usuario_id = %s", (uid,)
        ).fetchone()[0]


def _verificar_rechazo_atomico(nombre: str, uid, *, limite_no_nulo: bool, zona_no_nula: bool):
    """Tras un downgrade rechazado, todo debe quedar como estaba en 0012."""
    assert _revision(nombre) == "0012", "la revisión debe permanecer en 0012"
    assert _existe_columna(nombre, "limite_diario", "configuracion_vigente_desde")
    assert _existe_columna(nombre, "configuracion", "zona_vigente_desde")
    assert _existe_columna(nombre, "evento_uso", "reconciliacion")
    if limite_no_nulo:
        assert _marca_limite(nombre, uid) == MARCA, "la marca del límite debe conservar su valor exacto"
    else:
        assert _marca_limite(nombre, uid) is None
    if zona_no_nula:
        assert _marca_zona(nombre, uid) == MARCA, "la marca de zona debe conservar su valor exacto"
    else:
        assert _marca_zona(nombre, uid) is None


def test_escenario_original_rechaza_downgrade_y_conserva_disparo_25(base):
    """Límite efectivo de 1 min con marcas no nulas: el downgrade se rechaza y #25 sigue
    disparando el evento de 60 s sin clasificarlo como históricamente incierto."""
    uid = uuid.uuid4()
    with _conectar(base) as conn:
        _crear_usuario(conn, uid)
        _sembrar_limite(conn, uid, marca=MARCA, minutos=1)
        _sembrar_configuracion(conn, uid, marca=MARCA)
        _sembrar_regla_frecuente(conn, uid)

    resultado = _alembic(base, "downgrade", "0011")
    assert resultado.returncode != 0
    assert "evidencia de vigencia" in (resultado.stderr + resultado.stdout)

    _verificar_rechazo_atomico(base, uid, limite_no_nulo=True, zona_no_nula=True)

    # Verificación de #25 contra la base descartable, sin pasar por moveout_test.
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from app.modules.accounts.infrastructure.repositories import SqlConfigurationRepository
    from app.modules.contexts.infrastructure.active_context_repository import SqlActiveContextRepository
    from app.modules.daily_limit.infrastructure.daily_limit_repository import SqlDailyLimitRepository
    from app.modules.rules.infrastructure.rule_repository import SqlRuleRepository
    from app.modules.sync.infrastructure.config_version_repository import SqlConfigVersionRepository
    from app.modules.usage.application.sincronizar_uso import SincronizarUso
    from app.modules.usage.domain.entities import EventoUso
    from app.modules.usage.infrastructure.repositorio_lote import RepositorioSqlLoteUso

    motor = create_engine(f"postgresql+psycopg://moveout:cambiar_esto@127.0.0.1:5436/{base}")
    sesion_local = sessionmaker(bind=motor)
    fin = INICIO_EVENTO + timedelta(seconds=60)
    evento = EventoUso(
        event_id=uuid.uuid4(),
        occurred_at=fin,
        app_package="com.app.ejemplo",
        session_started_at=INICIO_EVENTO,
        session_ended_at=fin,
        usage_seconds=60,
        openings=1,
        config_version=1,
        local_intervention_id=None,
    )
    with sesion_local() as sesion:
        servicio = SincronizarUso(
            RepositorioSqlLoteUso(sesion), SqlDailyLimitRepository(sesion), SqlRuleRepository(sesion),
            SqlConfigurationRepository(sesion), SqlConfigVersionRepository(sesion),
            SqlActiveContextRepository(sesion), sesion.commit,
        )
        salida = servicio.ejecutar(uid, [evento])
    assert salida[0].status == "ACCEPTED"
    assert salida[0].intervention_id is not None, "el evento de 60 s debe disparar la intervención"

    with _conectar(base) as conn:
        reconciliacion = conn.execute(
            "SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = %s", (evento.event_id,)
        ).fetchone()[0]
    assert reconciliacion["limite_servidor"] is True
    assert reconciliacion["historia_limite_incierta"] is False, "no debe clasificarse como históricamente incierto"


def test_caso_a_solo_marca_limite_rechaza(base):
    """A: solo la marca de vigencia del límite es no nula."""
    uid = uuid.uuid4()
    with _conectar(base) as conn:
        _crear_usuario(conn, uid)
        _sembrar_limite(conn, uid, marca=MARCA)
        _sembrar_configuracion(conn, uid, marca=None)

    resultado = _alembic(base, "downgrade", "0011")
    assert resultado.returncode != 0
    assert "límite efectivo" in (resultado.stderr + resultado.stdout)
    _verificar_rechazo_atomico(base, uid, limite_no_nulo=True, zona_no_nula=False)


def test_caso_b_solo_marca_zona_rechaza(base):
    """B: solo la marca de vigencia de la zona horaria es no nula."""
    uid = uuid.uuid4()
    with _conectar(base) as conn:
        _crear_usuario(conn, uid)
        _sembrar_limite(conn, uid, marca=None)
        _sembrar_configuracion(conn, uid, marca=MARCA)

    resultado = _alembic(base, "downgrade", "0011")
    assert resultado.returncode != 0
    assert "zona horaria efectiva" in (resultado.stderr + resultado.stdout)
    _verificar_rechazo_atomico(base, uid, limite_no_nulo=False, zona_no_nula=True)


def test_caso_c_ambas_marcas_rechaza(base):
    """C: ambas marcas de vigencia no nulas."""
    uid = uuid.uuid4()
    with _conectar(base) as conn:
        _crear_usuario(conn, uid)
        _sembrar_limite(conn, uid, marca=MARCA)
        _sembrar_configuracion(conn, uid, marca=MARCA)

    resultado = _alembic(base, "downgrade", "0011")
    assert resultado.returncode != 0
    assert "evidencia de vigencia" in (resultado.stderr + resultado.stdout)
    _verificar_rechazo_atomico(base, uid, limite_no_nulo=True, zona_no_nula=True)


def test_caso_d_pendiente_sin_lotes_con_marcas_rechaza(base):
    """D: configuración pendiente (sin lotes recibidos) pero marcas ya no nulas."""
    uid = uuid.uuid4()
    with _conectar(base) as conn:
        _crear_usuario(conn, uid)
        _sembrar_limite(conn, uid, marca=MARCA)
        conn.execute(
            """INSERT INTO limite_diario_pendiente VALUES
               (%s, 1, '12:00', true, 2, '2026-10-09T15:00:00Z')""", (uid,),
        )
        conn.execute(
            "INSERT INTO limite_diario_pendiente_app VALUES (%s, 'com.app.ejemplo')", (uid,),
        )
        _sembrar_configuracion(conn, uid, marca=MARCA)
        conn.execute(
            "INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde) "
            "VALUES (%s, 'UTC', '2026-10-09T15:00:00Z')", (uid,),
        )

    resultado = _alembic(base, "downgrade", "0011")
    assert resultado.returncode != 0
    _verificar_rechazo_atomico(base, uid, limite_no_nulo=True, zona_no_nula=True)


def test_caso_e_filas_historicas_marcas_null_downgrade_permitido(base):
    """E: filas históricas con marcas NULL y sin reconciliaciones -> downgrade permitido
    y datos históricos preservados con tipos anteriores."""
    uid = uuid.uuid4()
    with _conectar(base) as conn:
        _crear_usuario(conn, uid)
        _sembrar_limite(conn, uid, marca=None)
        _sembrar_configuracion(conn, uid, marca=None)
        _sembrar_evento(conn, uid, segundos=60, version=1, reconciliacion=None)

    resultado = _alembic(base, "downgrade", "0011")
    assert resultado.returncode == 0, resultado.stderr
    assert _revision(base) == "0011"
    assert not _existe_columna(base, "limite_diario", "configuracion_vigente_desde")
    assert not _existe_columna(base, "configuracion", "zona_vigente_desde")
    with _conectar(base) as conn:
        fila = conn.execute(
            "SELECT segundos_uso, aperturas, version_configuracion "
            "FROM evento_uso WHERE usuario_id = %s", (uid,),
        ).fetchone()
        tipo = conn.execute(
            """SELECT data_type FROM information_schema.columns
               WHERE table_name = 'evento_uso' AND column_name = 'segundos_uso'"""
        ).fetchone()[0]
    assert fila == (60, 1, 1), "los datos históricos deben preservarse con tipos anteriores"
    assert tipo == "integer"


def test_caso_f_base_compatible_downgrade_y_reupgrade(base):
    """F: base compatible (marcas NULL, sin reconciliaciones) -> downgrade y re-upgrade
    exitosos, con las columnas restauradas."""
    uid = uuid.uuid4()
    with _conectar(base) as conn:
        _crear_usuario(conn, uid)
        _sembrar_limite(conn, uid, marca=None)
        _sembrar_configuracion(conn, uid, marca=None)

    bajada = _alembic(base, "downgrade", "0011")
    assert bajada.returncode == 0, bajada.stderr
    assert _revision(base) == "0011"
    assert not _existe_columna(base, "limite_diario", "configuracion_vigente_desde")

    subida = _alembic(base, "upgrade", "0012")
    assert subida.returncode == 0, subida.stderr
    assert _revision(base) == "0012"
    assert _existe_columna(base, "limite_diario", "configuracion_vigente_desde")
    assert _existe_columna(base, "configuracion", "zona_vigente_desde")


def test_caso_g_reconciliaciones_incompatibles_rechaza(base):
    """G: evento_uso con reconciliacion no nula -> la guarda existente rechaza el downgrade."""
    uid = uuid.uuid4()
    with _conectar(base) as conn:
        _crear_usuario(conn, uid)
        _sembrar_limite(conn, uid, marca=None)
        _sembrar_configuracion(conn, uid, marca=None)
        _sembrar_evento(conn, uid, reconciliacion='{"resultado": "SOLO_SERVIDOR"}')

    resultado = _alembic(base, "downgrade", "0011")
    assert resultado.returncode != 0
    assert "reconciliaciones" in (resultado.stderr + resultado.stdout)
    assert _revision(base) == "0012"
    assert _existe_columna(base, "evento_uso", "reconciliacion")


def test_caso_h_uuid_sin_incompatibilidad_tipos(base):
    """H: no hay incompatibilidad de tipos UUID entre 0012 y el esquema anterior.

    ``evento_uso.evento_uso_id`` e ``intervencion.evento_uso_id`` siguen siendo ``uuid``;
    la migración solo reorganiza la PK/FK (de clave simple a compuesta y viceversa), sin
    convertir el tipo. Se verifica que ambas columnas son ``uuid`` en 0012.
    """
    with _conectar(base) as conn:
        tipos = conn.execute(
            """SELECT table_name, column_name, data_type FROM information_schema.columns
               WHERE (table_name = 'evento_uso' AND column_name = 'evento_uso_id')
                  OR (table_name = 'intervencion' AND column_name = 'evento_uso_id')
               ORDER BY table_name"""
        ).fetchall()
    assert {(fila[0], fila[2]) for fila in tipos} == {("evento_uso", "uuid"), ("intervencion", "uuid")}


def test_caso_i_entero_fuera_de_rango_rechaza_atomicamente(base):
    """I: version_configuracion fuera del rango de integer -> el ALTER TYPE falla y el
    downgrade se revierte atómicamente, dejando la revisión en 0012 y los datos intactos."""
    uid = uuid.uuid4()
    with _conectar(base) as conn:
        _crear_usuario(conn, uid)
        _sembrar_limite(conn, uid, marca=None)
        _sembrar_configuracion(conn, uid, marca=None)
        # 2^31 no cabe en integer (máximo 2147483647), pero sí en numeric.
        _sembrar_evento(conn, uid, version=2**31, reconciliacion=None)

    resultado = _alembic(base, "downgrade", "0011")
    assert resultado.returncode != 0
    assert _revision(base) == "0012"
    assert _existe_columna(base, "limite_diario", "configuracion_vigente_desde")
    assert _existe_columna(base, "configuracion", "zona_vigente_desde")
    assert _existe_columna(base, "evento_uso", "reconciliacion")
    with _conectar(base) as conn:
        fila = conn.execute(
            "SELECT version_configuracion, segundos_uso FROM evento_uso WHERE usuario_id = %s", (uid,)
        ).fetchone()
    assert fila[0] == 2**31 and fila[1] == 60, "los datos deben permanecer intactos tras el rechazo"
