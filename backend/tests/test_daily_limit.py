import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import app, client_for, create_user, run
from app.shared.database import engine

URL = "/api/v1/me/daily-limit"


def scalar(statement: str, **values):
    with engine.connect() as connection:
        return connection.execute(text(statement), values).scalar_one()


def config_version(user_id: uuid.UUID) -> int | None:
    return scalar(
        "SELECT max(version_configuracion) FROM version_configuracion_usuario WHERE usuario_id = :id",
        id=user_id,
    )


def create_limit(
    user_id: uuid.UUID,
    *,
    app_packages: tuple[str, ...] = ("com.app.ejemplo",),
    base_minutes: int = 60,
    reset_time: str = "00:00",
) -> None:
    run(
        """INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio, extensiones_habilitadas,
               max_extensiones_diarias, fecha_actualizacion)
           VALUES (:user, :minutes, :reset, true, 2, '2026-10-09T15:00:00Z')""",
        user=user_id,
        minutes=base_minutes,
        reset=reset_time,
    )
    for package in app_packages:
        run("INSERT INTO limite_diario_app (usuario_id, paquete_app) VALUES (:user, :app)", user=user_id, app=package)


def create_pending(
    user_id: uuid.UUID,
    effective_from: datetime,
    *,
    app_packages: tuple[str, ...] = ("com.app.otra", "com.app.ejemplo"),
) -> None:
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:user, 90, '04:00', false, 1, :from)""",
        user=user_id,
        **{"from": effective_from},
    )
    for package in app_packages:
        run(
            "INSERT INTO limite_diario_pendiente_app (usuario_id, paquete_app) VALUES (:user, :app)",
            user=user_id,
            app=package,
        )


def test_sin_limite_guardado_devuelve_los_valores_por_defecto_con_version_0(client, user_id):
    response = client.get(URL)

    assert response.status_code == 200
    assert response.headers["ETag"] == '"0"'
    assert response.json() == {
        "data": {
            "app_packages": [],
            "base_minutes": 60,
            "reset_time": "00:00",
            "active_break_extensions_enabled": True,
            "max_daily_extensions": 2,
            "version": 0,
            "updated_at": None,
            "pending": None,
        }
    }
    assert scalar("SELECT count(*) FROM limite_diario") == 0


def test_devuelve_el_limite_vigente_con_pending_null_como_en_el_contrato(client, user_id):
    create_limit(user_id)

    response = client.get(URL)

    assert response.status_code == 200
    assert response.headers["ETag"] == '"1"'
    assert response.json() == {
        "data": {
            "app_packages": ["com.app.ejemplo"],
            "base_minutes": 60,
            "reset_time": "00:00",
            "active_break_extensions_enabled": True,
            "max_daily_extensions": 2,
            "version": 1,
            "updated_at": "2026-10-09T15:00:00Z",
            "pending": None,
        }
    }


def test_la_hora_de_reinicio_va_sin_segundos_y_las_apps_ordenadas(client, user_id):
    create_limit(user_id, app_packages=("com.app.zeta", "com.app.alfa"), reset_time="04:30")

    data = client.get(URL).json()["data"]

    assert data["reset_time"] == "04:30"
    assert data["app_packages"] == ["com.app.alfa", "com.app.zeta"]


def test_muestra_la_configuracion_pendiente_sin_aplicarla_antes_de_tiempo(client, user_id):
    create_limit(user_id)
    effective_from = datetime.now(timezone.utc) + timedelta(hours=3)
    create_pending(user_id, effective_from)

    response = client.get(URL)

    data = response.json()["data"]
    assert response.headers["ETag"] == '"1"'
    assert (data["base_minutes"], data["version"]) == (60, 1)
    assert data["pending"] == {
        "configuration": {
            "app_packages": ["com.app.ejemplo", "com.app.otra"],
            "base_minutes": 90,
            "reset_time": "04:00",
            "active_break_extensions_enabled": False,
            "max_daily_extensions": 1,
        },
        "effective_from": effective_from.isoformat().replace("+00:00", "Z"),
    }
    assert config_version(user_id) is None


def test_la_pendiente_pasa_a_vigente_al_cruzar_el_reinicio(client, user_id):
    create_limit(user_id)
    create_pending(user_id, datetime.now(timezone.utc) - timedelta(minutes=1))

    response = client.get(URL)

    data = response.json()["data"]
    assert response.headers["ETag"] == '"2"'
    assert data["app_packages"] == ["com.app.ejemplo", "com.app.otra"]
    assert (data["base_minutes"], data["reset_time"]) == (90, "04:00")
    assert (data["active_break_extensions_enabled"], data["max_daily_extensions"]) == (False, 1)
    assert (data["version"], data["pending"]) == (2, None)
    assert scalar("SELECT count(*) FROM limite_diario_pendiente") == 0
    assert scalar("SELECT count(*) FROM limite_diario_pendiente_app") == 0
    assert scalar("SELECT minutos_base FROM limite_diario WHERE usuario_id = :id", id=user_id) == 90
    assert config_version(user_id) == 2


def test_aplicar_la_pendiente_ocurre_una_sola_vez(client, user_id):
    create_limit(user_id)
    create_pending(user_id, datetime.now(timezone.utc) - timedelta(minutes=1))

    client.get(URL)
    second = client.get(URL)

    assert second.json()["data"]["version"] == 2
    assert config_version(user_id) == 2


def test_no_muestra_el_limite_de_otra_persona(client, user_id):
    other = create_user()
    create_limit(other, base_minutes=120)

    response = client.get(URL)

    assert response.json()["data"]["version"] == 0
    assert response.json()["data"]["base_minutes"] == 60
    assert client_for(other).get(URL).json()["data"]["base_minutes"] == 120


def test_sin_token_responde_401():
    response = TestClient(app).get(URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"
