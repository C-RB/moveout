"""Base de pruebas aparte (moveout_test), creada desde las migraciones en cada ejecución."""
import os
from pathlib import Path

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

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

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


def run(statement: str, **values):
    with engine.begin() as connection:
        connection.execute(text(statement), values)
