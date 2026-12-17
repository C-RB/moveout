import hashlib
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from sqlalchemy import create_engine, make_url, text

BACKEND = Path(__file__).resolve().parents[1]


def database_url_from_env_file() -> str:
    lines = (BACKEND.parent / ".env").read_text().splitlines()
    return dict(line.split("=", 1) for line in lines if "=" in line)["DATABASE_URL"]


ADMIN_URL = make_url(os.environ.get("DATABASE_URL") or database_url_from_env_file())
TEST_URL = ADMIN_URL.set(database="moveout_test")

os.environ["DATABASE_URL"] = TEST_URL.render_as_string(hide_password=False)
os.environ["JWT_SECRET"] = "secreto-solo-para-pruebas-de-32-bytes"
os.environ["CURRENT_TERMS_VERSION"] = "prueba-vigente"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.modules.accounts.api.dependencies import get_auth_rate_limiter  # noqa: E402
from app.shared import database as database_module  # noqa: E402
from app.shared.database import engine  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database():
    admin = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text("DROP DATABASE IF EXISTS moveout_test WITH (FORCE)"))
        connection.execute(text("CREATE DATABASE moveout_test"))
    config = Config(BACKEND / "alembic.ini")
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    command.upgrade(config, "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables(database):
    get_auth_rate_limiter().limpiar()
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE usuario, ejercicio, definicion_trofeo, finalidad, version_terminos CASCADE"))


def run(statement: str, **values):
    with engine.begin() as connection:
        connection.execute(text(statement), values)


def create_user() -> uuid.UUID:
    user_id = uuid.uuid4()
    run(
        "INSERT INTO usuario (usuario_id, email, password_hash) VALUES (:id, :email, 'x')",
        id=user_id,
        email=f"{user_id}@example.com",
    )
    return user_id


def create_context(user_id: uuid.UUID, activity_type: str = "ESTIRAMIENTO") -> uuid.UUID:
    context_id = uuid.uuid4()
    run(
        "INSERT INTO contexto (contexto_id, usuario_id, nombre, icono) VALUES (:id, :user, 'Casa', 'home')",
        id=context_id,
        user=user_id,
    )
    run(
        "INSERT INTO contexto_tipo_actividad (contexto_id, tipo_actividad) VALUES (:id, :type)",
        id=context_id,
        type=activity_type,
    )
    return context_id


def create_rule(
    user_id: uuid.UUID,
    rule_type: str = "LONG_SESSION",
    *,
    enabled: bool = True,
    app_packages: tuple[str, ...] = ("com.app.ejemplo",),
    deleted: bool = False,
) -> uuid.UUID:
    rule_id = uuid.uuid4()
    long_session = rule_type == "LONG_SESSION"
    run(
        """INSERT INTO regla (regla_id, usuario_id, tipo_regla, habilitada, minutos_maximos,
               minutos_descanso, minutos_uso_maximo, minutos_ventana, fecha_eliminacion)
           VALUES (:id, :user, :type, :enabled, :max, :rest, :usage, :window,
               CASE WHEN :deleted THEN now() END)""",
        id=rule_id,
        user=user_id,
        type=rule_type,
        enabled=enabled,
        max=30 if long_session else None,
        rest=5 if long_session else None,
        usage=None if long_session else 20,
        window=None if long_session else 60,
        deleted=deleted,
    )
    for package in app_packages:
        run("INSERT INTO regla_app (regla_id, paquete_app) VALUES (:id, :app)", id=rule_id, app=package)
    return rule_id


def create_intervention(user_id: uuid.UUID, rule_ids: tuple[uuid.UUID, ...] = ()) -> uuid.UUID:
    event_id, intervention_id = uuid.uuid4(), uuid.uuid4()
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion, fin_sesion,
               fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :user, 'com.app.ejemplo', '2026-10-09T14:00:00Z', '2026-10-09T14:30:00Z',
               '2026-10-09T14:30:00Z', 60, 1, 1)""",
        id=event_id,
        user=user_id,
    )
    run(
        """INSERT INTO intervencion (intervencion_id, usuario_id, evento_uso_id, por_limite_diario,
               nivel_solicitado, nivel_aplicado)
           VALUES (:id, :user, :event, :limite, 'SUAVE', 'SUAVE')""",
        id=intervention_id,
        user=user_id,
        event=event_id,
        limite=not rule_ids,
    )
    for rule_id in rule_ids:
        run(
            "INSERT INTO intervencion_regla (intervencion_id, regla_id) VALUES (:id, :rule)",
            id=intervention_id,
            rule=rule_id,
        )
    return intervention_id


def create_exercise(
    name: str,
    *,
    repetitions: int | None = 5,
    active_seconds: int | None = None,
    published: bool = True,
    difficulty: int = 1,
) -> uuid.UUID:
    exercise_id = uuid.uuid4()
    run(
        """INSERT INTO ejercicio (ejercicio_id, nombre, categoria, dificultad, series, repeticiones,
               segundos_activos, segundos_por_repeticion, espacio_requerido, referencia_fuente)
           VALUES (:id, :name, 'ESTIRAMIENTO', :difficulty, 1, :reps, :active, :per_rep,
               'Espacio despejado', 'Fuente de prueba')""",
        id=exercise_id,
        name=name,
        difficulty=difficulty,
        reps=repetitions,
        active=active_seconds,
        per_rep=4 if repetitions else None,
    )
    for table in ("ejercicio_paso", "ejercicio_precaucion", "ejercicio_senal_detencion"):
        run(f"INSERT INTO {table} (ejercicio_id, orden, texto) VALUES (:id, 1, 'Texto')", id=exercise_id)
    if published:
        for reviewer in ("Revisor de prueba 1", "Revisor de prueba 2"):
            run(
                "INSERT INTO ejercicio_revision (ejercicio_id, revisor_nombre) VALUES (:id, :name)",
                id=exercise_id,
                name=reviewer,
            )
        run("UPDATE ejercicio SET publicado = true WHERE ejercicio_id = :id", id=exercise_id)
    return exercise_id


def client_for(user_id: uuid.UUID) -> TestClient:
    sesion_id = uuid.uuid4()
    expiracion = datetime.now(timezone.utc) + timedelta(days=7)
    with database_module.SessionLocal.begin() as session:
        session.execute(text("""INSERT INTO sesion
           (sesion_id, usuario_id, familia_sesion_id, token_renovacion_hash, fecha_expiracion)
           VALUES (:sesion_id, :usuario_id, :familia_id, :hash, :expiracion)"""), {
            "sesion_id": sesion_id,
            "usuario_id": user_id,
            "familia_id": uuid.uuid4(),
            "hash": hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
            "expiracion": expiracion,
        })
    claims = {
        "sub": str(user_id),
        "sid": str(sesion_id),
        "exp": int(time.time()) + 900,
    }
    token = jwt.encode(claims, os.environ["JWT_SECRET"], algorithm="HS256")
    return TestClient(app, headers={"Authorization": f"Bearer {token}"})


@pytest.fixture
def user_id() -> uuid.UUID:
    return create_user()


@pytest.fixture
def client(user_id) -> TestClient:
    return client_for(user_id)


def crear_finalidad(codigo="LOCATION", version="1"):
    run("INSERT INTO finalidad VALUES (:codigo, true) ON CONFLICT DO NOTHING", codigo=codigo)
    run(
        """INSERT INTO finalidad_version (codigo_finalidad, version_texto, texto, duracion)
           VALUES (:codigo, :version, 'Texto de prueba', 'Una semana') ON CONFLICT DO NOTHING""",
        codigo=codigo, version=version,
    )


def conceder_ubicacion(user_id):
    crear_finalidad()
    run(
        """INSERT INTO consentimiento (consentimiento_id, usuario_id, codigo_finalidad,
                                      version_texto, estado_consentimiento, fecha_evento)
           VALUES (:id, :usuario, 'LOCATION', '1', 'GRANTED', '2026-01-01T00:00:00Z')""",
        id=uuid.uuid4(), usuario=user_id,
    )


@pytest.fixture
def con_ubicacion(user_id):
    conceder_ubicacion(user_id)
