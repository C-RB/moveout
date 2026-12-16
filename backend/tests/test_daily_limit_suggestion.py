import uuid
from datetime import datetime, time, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import app, create_user, run
from app.shared.database import engine
from app.shared.logical_day import calcular_dia_logico, dia_logico_de_fecha

URL = "/api/v1/me/daily-limit/suggestion"
APP = "com.app.ejemplo"


def scalar(statement: str):
    with engine.connect() as connection:
        return connection.execute(text(statement)).scalar_one()


def utc_text(instant: datetime) -> str:
    return instant.isoformat().replace("+00:00", "Z")


def day(offset: int, zone: str = "UTC", reset_time: time = time(0, 0)):
    """offset 0 es el día lógico en curso; 1 es ayer."""
    today = calcular_dia_logico(datetime.now(timezone.utc), zone, reset_time)
    return dia_logico_de_fecha(today.logical_day - timedelta(days=offset), zone, reset_time)


def set_time_zone(user_id: uuid.UUID, zone: str = "UTC") -> None:
    run("INSERT INTO configuracion (usuario_id, zona_horaria) VALUES (:user, :zone)", user=user_id, zone=zone)


def add_usage(user_id: uuid.UUID, offset: int, seconds: int, app_package: str = APP) -> None:
    occurred_at = day(offset).starts_at + timedelta(hours=23)
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion, fin_sesion,
               fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :user, :app, :start, :at, :at, :seconds, 1, 1)""",
        id=uuid.uuid4(), user=user_id, app=app_package, start=occurred_at - timedelta(seconds=max(seconds, 1)),
        at=occurred_at, seconds=seconds,
    )


def add_coverage(user_id: uuid.UUID, offset: int, state: str = "AVAILABLE", app_package: str = APP) -> None:
    covered = day(offset)
    run(
        """INSERT INTO evento_cobertura (evento_cobertura_id, usuario_id, paquete_app, inicio_intervalo,
               fin_intervalo, estado_monitoreo, version_configuracion, fecha_ocurrencia)
           VALUES (:id, :user, :app, :start, :end, :state, 1, :end)""",
        id=uuid.uuid4(), user=user_id, app=app_package, start=covered.starts_at, end=covered.ends_at, state=state,
    )


def observed_day(user_id: uuid.UUID, offset: int, seconds: int, app_package: str = APP) -> None:
    add_coverage(user_id, offset, app_package=app_package)
    add_usage(user_id, offset, seconds, app_package)


@pytest.fixture(autouse=True)
def zona_utc(user_id):
    set_time_zone(user_id)


def test_sugiere_la_media_de_los_ultimos_7_dias_completos_redondeada_hacia_arriba(client, user_id):
    for offset, seconds in zip(range(1, 8), [3000, 3200, 3400, 3500, 3600, 3800, 3999]):
        observed_day(user_id, offset, seconds)

    response = client.get(URL, params={"app_package": APP})

    assert response.status_code == 200
    # Media exacta 24499/7 = 3499.86 s = 58.33 min.
    assert response.json() == {
        "data": {
            "suggested_minutes": 59,
            "average_daily_seconds": 3500,
            "observed_days": 7,
            "from": utc_text(day(7).starts_at),
            "to": utc_text(day(0).starts_at),
            "method": "MEAN_LAST_7_DAYS",
            "reason": None,
        }
    }


def test_ignora_el_dia_en_curso_y_los_dias_anteriores_a_la_semana(client, user_id):
    observed_day(user_id, 1, 600)
    observed_day(user_id, 0, 50000)
    observed_day(user_id, 8, 50000)

    data = client.get(URL, params={"app_package": APP}).json()["data"]

    assert (data["observed_days"], data["average_daily_seconds"], data["suggested_minutes"]) == (1, 600, 10)


def test_solo_promedia_dias_con_cobertura_conocida(client, user_id):
    observed_day(user_id, 1, 1200)
    observed_day(user_id, 2, 2400)
    add_usage(user_id, 3, 9000)  # sin cobertura: UNKNOWN
    observed_day(user_id, 4, 9000)
    add_coverage(user_id, 4, "UNAVAILABLE")  # parcial: el monitoreo se cayó ese día

    data = client.get(URL, params={"app_package": APP}).json()["data"]

    assert (data["observed_days"], data["average_daily_seconds"], data["suggested_minutes"]) == (2, 1800, 30)


def test_un_dia_cubierto_sin_uso_cuenta_como_cero(client, user_id):
    observed_day(user_id, 1, 3600)
    add_coverage(user_id, 2)

    data = client.get(URL, params={"app_package": APP}).json()["data"]

    assert (data["observed_days"], data["average_daily_seconds"], data["suggested_minutes"]) == (2, 1800, 30)


def test_sin_uso_sugiere_al_menos_un_minuto(client, user_id):
    add_coverage(user_id, 1)

    data = client.get(URL, params={"app_package": APP}).json()["data"]

    assert (data["observed_days"], data["average_daily_seconds"], data["suggested_minutes"]) == (1, 0, 1)


def test_suma_las_apps_pedidas_e_ignora_las_demas(client, user_id):
    observed_day(user_id, 1, 600)
    observed_day(user_id, 1, 1200, app_package="com.app.otra")
    observed_day(user_id, 1, 9000, app_package="com.app.ajena")
    observed_day(user_id, 2, 9000, app_package="com.app.ajena")

    response = client.get(URL, params=[("app_package", APP), ("app_package", "com.app.otra"), ("app_package", APP)])

    data = response.json()["data"]
    assert (data["observed_days"], data["average_daily_seconds"], data["suggested_minutes"]) == (1, 1800, 30)


def test_no_mezcla_datos_de_otra_persona(client, user_id):
    other = create_user()
    observed_day(other, 1, 3600)

    assert client.get(URL, params={"app_package": APP}).json()["data"]["observed_days"] == 0


def test_sin_datos_responde_insufficient_data(client, user_id):
    response = client.get(URL, params={"app_package": APP})

    assert response.status_code == 200
    assert response.json()["data"] == {
        "suggested_minutes": None,
        "average_daily_seconds": None,
        "observed_days": 0,
        "from": utc_text(day(7).starts_at),
        "to": utc_text(day(0).starts_at),
        "method": "MEAN_LAST_7_DAYS",
        "reason": "INSUFFICIENT_DATA",
    }


def test_los_dias_siguen_la_hora_de_reinicio_vigente(client, user_id):
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio) VALUES (:user, 60, '04:00')",
        user=user_id,
    )

    data = client.get(URL, params={"app_package": APP}).json()["data"]

    assert data["from"] == utc_text(day(7, reset_time=time(4, 0)).starts_at)
    assert data["to"] == utc_text(day(0, reset_time=time(4, 0)).starts_at)


def test_solo_sugiere_sin_guardar_nada(client, user_id):
    observed_day(user_id, 1, 3600)

    client.get(URL, params={"app_package": APP})

    assert scalar("SELECT count(*) FROM limite_diario") == 0


@pytest.mark.parametrize("params", [
    {},
    {"app_package": ""},
    {"app_package": "com app"},
    {"app_package": "a" * 256},
])
def test_sin_app_package_valido_responde_400(client, user_id, params):
    response = client.get(URL, params=params)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_QUERY"


def test_sugerencia_sin_token_responde_401():
    response = TestClient(app).get(URL, params={"app_package": APP})

    assert response.status_code == 401
