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
        connection.execute(text("TRUNCATE usuario, ejercicio, definicion_trofeo CASCADE"))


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
    run(
        """INSERT INTO sesion
           (sesion_id, usuario_id, familia_sesion_id, token_renovacion_hash, fecha_expiracion)
           VALUES (:sesion_id, :usuario_id, :familia_id, :hash, :expiracion)""",
        sesion_id=sesion_id,
        usuario_id=user_id,
        familia_id=uuid.uuid4(),
        hash=hashlib.sha256(uuid.uuid4().bytes).hexdigest(),
        expiracion=expiracion,
    )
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
