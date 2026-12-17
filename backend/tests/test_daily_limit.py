import uuid
from datetime import datetime, time, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import app, client_for, create_user, run
from app.shared.database import engine
from app.shared.logical_day import calcular_dia_logico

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


# --- PUT /me/daily-limit (#12) ---

BODY = {
    "app_packages": ["com.app.ejemplo"],
    "base_minutes": 60,
    "reset_time": "00:00",
    "active_break_extensions_enabled": True,
    "max_daily_extensions": 2,
}


def put(client: TestClient, version: str | None, **changes):
    headers = {} if version is None else {"If-Match": f'"{version}"'}
    return client.put(URL, json={**BODY, **changes}, headers=headers)


def set_time_zone(user_id: uuid.UUID, zone: str) -> None:
    run("INSERT INTO configuracion (usuario_id, zona_horaria) VALUES (:user, :zone)", user=user_id, zone=zone)


def next_logical_day(zone: str, reset_time: time) -> str:
    starts_at = calcular_dia_logico(datetime.now(timezone.utc), zone, reset_time).ends_at
    return starts_at.isoformat().replace("+00:00", "Z")


def stored(statement: str, user_id: uuid.UUID):
    return scalar(statement, id=user_id)


def test_el_primer_guardado_rige_de_inmediato(client, user_id):
    response = put(client, "0", app_packages=["com.app.otra", "com.app.ejemplo"], base_minutes=45)

    assert response.status_code == 200
    assert response.headers["ETag"] == '"1"'
    data = response.json()["data"]
    assert data["app_packages"] == ["com.app.ejemplo", "com.app.otra"]
    assert (data["base_minutes"], data["version"], data["pending"]) == (45, 1, None)
    assert data["updated_at"] is not None
    assert stored("SELECT minutos_base FROM limite_diario WHERE usuario_id = :id", user_id) == 45
    assert config_version(user_id) == 2
    assert client.get(URL).json()["data"] == data


def test_el_primer_guardado_exige_if_match_0(client, user_id):
    response = put(client, "1")

    assert response.status_code == 412
    assert response.json()["error"]["code"] == "VERSION_CONFLICT"
    assert scalar("SELECT count(*) FROM limite_diario") == 0


def test_if_match_0_no_pisa_un_limite_ya_guardado(client, user_id):
    create_limit(user_id)

    assert put(client, "0", base_minutes=30).status_code == 412


def test_un_cambio_queda_pendiente_para_el_siguiente_dia_logico(client, user_id):
    create_limit(user_id)

    response = put(client, "1", base_minutes=90, app_packages=["com.app.otra"])

    assert response.status_code == 200
    assert response.headers["ETag"] == '"2"'
    data = response.json()["data"]
    assert (data["base_minutes"], data["app_packages"], data["version"]) == (60, ["com.app.ejemplo"], 2)
    assert data["pending"] == {
        "configuration": {**BODY, "base_minutes": 90, "app_packages": ["com.app.otra"]},
        # Sin configuración guardada se usa America/Santiago, como en metrics.
        "effective_from": next_logical_day("America/Santiago", time(0, 0)),
    }
    assert stored("SELECT minutos_base FROM limite_diario WHERE usuario_id = :id", user_id) == 60
    assert config_version(user_id) == 2


def test_la_frontera_usa_la_zona_y_el_reinicio_vigentes(client, user_id):
    set_time_zone(user_id, "Asia/Tokyo")
    create_limit(user_id, reset_time="04:00")

    response = put(client, "1", reset_time="10:00")

    pending = response.json()["data"]["pending"]
    assert pending["configuration"]["reset_time"] == "10:00"
    assert pending["effective_from"] == next_logical_day("Asia/Tokyo", time(4, 0))


def test_el_cambio_programado_rige_al_cruzar_el_reinicio(client, user_id):
    create_limit(user_id)
    put(client, "1", base_minutes=90)
    run("UPDATE limite_diario_pendiente SET vigente_desde = now() - interval '1 minute'")

    data = client.get(URL).json()["data"]

    assert (data["base_minutes"], data["version"], data["pending"]) == (90, 3, None)
    assert config_version(user_id) == 3


def test_un_nuevo_cambio_reemplaza_la_pendiente(client, user_id):
    create_limit(user_id)
    put(client, "1", base_minutes=90)

    response = put(client, "2", base_minutes=120)

    assert response.json()["data"]["pending"]["configuration"]["base_minutes"] == 120
    assert scalar("SELECT count(*) FROM limite_diario_pendiente") == 1


def test_volver_a_la_configuracion_vigente_cancela_la_pendiente(client, user_id):
    create_limit(user_id)
    put(client, "1", base_minutes=90, app_packages=["com.app.otra"])

    response = put(client, "2")

    assert response.headers["ETag"] == '"3"'
    assert response.json()["data"]["pending"] is None
    assert scalar("SELECT count(*) FROM limite_diario_pendiente") == 0
    assert scalar("SELECT count(*) FROM limite_diario_pendiente_app") == 0
    assert config_version(user_id) == 3


def test_repetir_la_configuracion_vigente_no_cambia_la_version(client, user_id):
    create_limit(user_id)
    antes = client.get(URL).json()["data"]

    response = put(client, "1")

    assert response.headers["ETag"] == '"1"'
    assert response.json()["data"] == antes
    assert config_version(user_id) is None


def test_repetir_la_pendiente_no_cambia_la_version(client, user_id):
    create_limit(user_id)
    antes = put(client, "1", base_minutes=90).json()["data"]

    response = put(client, "2", base_minutes=90)

    assert response.headers["ETag"] == '"2"'
    assert response.json()["data"] == antes
    assert config_version(user_id) == 2


def test_tras_el_reinicio_la_version_anterior_ya_no_sirve(client, user_id):
    # Aplicar la pendiente cambió el recurso: el cliente debe volver a leerlo.
    create_limit(user_id)
    put(client, "1", base_minutes=90)
    run("UPDATE limite_diario_pendiente SET vigente_desde = now() - interval '1 minute'")

    assert put(client, "2", base_minutes=120).status_code == 412
    assert put(client, "3", base_minutes=120).status_code == 200


def test_una_version_vieja_responde_412(client, user_id):
    create_limit(user_id)
    put(client, "1", base_minutes=90)

    response = put(client, "1", base_minutes=120)

    assert response.status_code == 412
    assert response.json()["error"]["code"] == "VERSION_CONFLICT"
    assert client.get(URL).json()["data"]["pending"]["configuration"]["base_minutes"] == 90


def test_no_toca_el_limite_de_otra_persona(client, user_id):
    other = create_user()
    create_limit(other)

    assert put(client, "1", base_minutes=90).status_code == 412
    assert scalar("SELECT count(*) FROM limite_diario_pendiente") == 0


@pytest.mark.parametrize("changes, field, issue", [
    ({"app_packages": []}, "app_packages", "empty"),
    ({"app_packages": ["com.app.ejemplo", "com.app.ejemplo"]}, "app_packages", "duplicated"),
    ({"base_minutes": 0}, "base_minutes", "too_small"),
    ({"base_minutes": 1441}, "base_minutes", "too_large"),
    ({"max_daily_extensions": -1}, "max_daily_extensions", "too_small"),
])
def test_rechaza_valores_fuera_de_las_reglas(client, user_id, changes, field, issue):
    create_limit(user_id)

    response = put(client, "1", **changes)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert {"field": field, "issue": issue} in response.json()["error"]["details"]
    assert scalar("SELECT count(*) FROM limite_diario_pendiente") == 0


@pytest.mark.parametrize("changes", [
    {"reset_time": "24:00"},
    {"reset_time": "4:00"},
    {"reset_time": "04:00:00"},
    {"base_minutes": "60"},
    {"base_minutes": 60.5},
    {"base_minutes": 40000},
    {"active_break_extensions_enabled": None},
    {"app_packages": ["com app"]},
    {"extra": 1},
])
def test_rechaza_un_cuerpo_mal_formado(client, user_id, changes):
    create_limit(user_id)

    response = put(client, "1", **changes)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_los_cinco_campos_son_obligatorios(client, user_id):
    body = {k: v for k, v in BODY.items() if k != "max_daily_extensions"}

    response = client.put(URL, json=body, headers={"If-Match": '"0"'})

    assert response.status_code == 422


def test_put_sin_if_match_responde_422(client, user_id):
    response = put(client, None)

    assert response.status_code == 422
    assert response.json()["error"]["details"] == [{"field": "If-Match", "issue": "required"}]


def test_put_sin_token_responde_401():
    response = TestClient(app).put(URL, json=BODY, headers={"If-Match": '"0"'})

    assert response.status_code == 401
