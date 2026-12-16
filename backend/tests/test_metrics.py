import uuid
from datetime import datetime, timedelta

import pytest
from conftest import create_exercise, run
from fastapi.testclient import TestClient

from app.main import app

URL = "/api/v1/metrics"
WEEKLY = "/api/v1/metrics/weekly-summary"
PILOT = "/api/v1/metrics/pilot-indicators"


def utc(day: int, hour: int) -> str:
    return f"2026-10-{day:02d}T{hour:02d}:00:00Z"


def seed_timezone(user_id: uuid.UUID) -> None:
    run(
        "INSERT INTO configuracion (usuario_id, nivel_intervencion, zona_horaria) "
        "VALUES (:user, 'SUAVE', 'UTC')",
        user=user_id,
    )
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio) "
        "VALUES (:user, 60, '00:00')",
        user=user_id,
    )


def _session_start(at: str, seconds: int) -> str:
    start = datetime.fromisoformat(at.replace("Z", "+00:00")) - timedelta(seconds=seconds)
    return start.isoformat().replace("+00:00", "Z")


def seed_usage(user_id: uuid.UUID, *, at: str, app: str = "com.app.ejemplo", seconds: int = 600, openings: int = 1) -> None:
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion, fin_sesion,
               fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :user, :app, :start, :at, :at, :seconds, :openings, 1)""",
        id=uuid.uuid4(),
        user=user_id,
        app=app,
        start=_session_start(at, seconds),
        at=at,
        seconds=seconds,
        openings=openings,
    )


def seed_pause(user_id: uuid.UUID, exercise_id: uuid.UUID, *, at: str, active_seconds: int) -> uuid.UUID:
    pause_id = uuid.uuid4()
    run(
        """INSERT INTO pausa (pausa_id, usuario_id, pausa_local_id, ejercicio_id, origen, tipo_pausa,
               metodo_verificacion, estado_pausa, fecha_inicio, series_efectivas, repeticiones_efectivas,
               segundos_descanso_efectivos, duracion_estimada_segundos, version_configuracion)
           VALUES (:id, :user, :local, :ex, 'MANUAL', 'ESTIRAMIENTO_RAPIDO', 'MANUAL', 'COMPLETED',
               :at, 1, 5, 0, 20, 1)""",
        id=pause_id, user=user_id, local=uuid.uuid4(), ex=exercise_id, at=at,
    )
    run(
        """INSERT INTO resultado_pausa (resultado_pausa_id, pausa_id, metodo, desenlace_pausa,
               repeticiones_contadas, series_completadas, segundos_activos, actividad_cumplida, fecha_ocurrencia)
           VALUES (:id, :pause, 'MANUAL', 'COMPLETED', 5, 1, :active, true, :at)""",
        id=uuid.uuid4(), pause=pause_id, active=active_seconds, at=at,
    )
    return pause_id


def seed_intervention(user_id: uuid.UUID, *, at: str, state: str = "PENDING", postponements: int = 0) -> uuid.UUID:
    event_id = uuid.uuid4()
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion, fin_sesion,
               fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :user, 'com.app.ejemplo', :start, :at, :at, 60, 1, 1)""",
        id=event_id, user=user_id, start=_session_start(at, 60), at=at,
    )
    intervention_id = uuid.uuid4()
    run(
        """INSERT INTO intervencion (intervencion_id, usuario_id, evento_uso_id, por_limite_diario,
               nivel_solicitado, nivel_aplicado, estado_intervencion, aplazamientos, fecha_creacion)
           VALUES (:id, :user, :event, false, 'SUAVE', 'SUAVE', :state, :postponements, :at)""",
        id=intervention_id, user=user_id, event=event_id, state=state, postponements=postponements, at=at,
    )
    return intervention_id


def seed_reward(user_id: uuid.UUID, *, at: str, minutes: int, pause_id: uuid.UUID) -> None:
    run(
        """INSERT INTO recompensa (recompensa_id, usuario_id, operacion_id, pausa_id, dia_logico, minutos, fecha_otorgamiento)
           VALUES (:id, :user, :op, :pause, '2026-10-09', :minutes, :at)""",
        id=uuid.uuid4(), user=user_id, op=uuid.uuid4(), pause=pause_id, minutes=minutes, at=at,
    )


def seed_coverage(user_id: uuid.UUID, *, start: str, end: str, monitoring: str) -> None:
    run(
        """INSERT INTO evento_cobertura (evento_cobertura_id, usuario_id, paquete_app, inicio_intervalo,
               fin_intervalo, estado_monitoreo, version_configuracion, fecha_ocurrencia)
           VALUES (:id, :user, 'com.app.ejemplo', :start, :end, :monitoring, 1, :start)""",
        id=uuid.uuid4(), user=user_id, start=start, end=end, monitoring=monitoring,
    )


def test_resumen_con_uso_y_cobertura(client, user_id):
    seed_timezone(user_id)
    seed_usage(user_id, at=utc(9, 12), seconds=600, openings=2)
    seed_usage(user_id, at=utc(9, 13), seconds=300, openings=1)
    seed_coverage(user_id, start=utc(9, 0), end=utc(10, 0), monitoring="AVAILABLE")

    response = client.get(URL, params={"from": utc(9, 0), "to": utc(10, 0)})

    assert response.status_code == 200
    summary = response.json()["data"]["summary"]
    assert summary["screen_seconds"] == 900
    assert summary["openings"] == 3
    assert summary["movement_minutes"] == 0.0
    assert summary["pauses_proposed"] == 0
    assert summary["pauses_completed"] == 0
    assert summary["coverage"] == "COMPLETE"
    assert response.json()["data"]["groups"] == []


def test_resumen_con_pausas_y_extensiones(client, user_id):
    seed_timezone(user_id)
    exercise = create_exercise("Cuello")
    pause = seed_pause(user_id, exercise, at=utc(9, 12), active_seconds=300)
    seed_pause(user_id, exercise, at=utc(9, 13), active_seconds=120)
    seed_intervention(user_id, at=utc(9, 12), state="PAUSE_ACCEPTED")
    seed_reward(user_id, at=utc(9, 14), minutes=5, pause_id=pause)

    response = client.get(URL, params={"from": utc(9, 0), "to": utc(10, 0)})

    summary = response.json()["data"]["summary"]
    assert summary["movement_minutes"] == 7.0
    assert summary["pauses_proposed"] == 1
    assert summary["pauses_completed"] == 2
    assert summary["extensions"] == {
        "count": 1,
        "minutes": 5,
        "by_source": [{"source": "PAUSA_ACTIVA", "count": 1, "minutes": 5}],
    }


def test_cobertura_parcial_y_desconocida(client, user_id):
    seed_timezone(user_id)
    seed_usage(user_id, at=utc(9, 12))
    seed_coverage(user_id, start=utc(9, 0), end=utc(10, 0), monitoring="UNAVAILABLE")

    partial = client.get(URL, params={"from": utc(9, 0), "to": utc(10, 0)}).json()["data"]["summary"]
    unknown = client.get(URL, params={"from": utc(8, 0), "to": utc(9, 0)}).json()["data"]["summary"]

    assert partial["coverage"] == "PARTIAL"
    assert unknown["coverage"] == "UNKNOWN"


def test_agrupa_por_dia(client, user_id):
    seed_timezone(user_id)
    seed_usage(user_id, at=utc(9, 12), seconds=600)
    seed_usage(user_id, at=utc(10, 12), seconds=300)

    response = client.get(URL, params={"from": utc(9, 0), "to": utc(11, 0), "group_by": "DAY"})

    groups = response.json()["data"]["groups"]
    assert [group["logical_day"] for group in groups] == ["2026-10-09", "2026-10-10"]
    assert [group["metrics"]["screen_seconds"] for group in groups] == [600, 300]


def test_agrupa_por_app(client, user_id):
    seed_timezone(user_id)
    seed_usage(user_id, at=utc(9, 12), app="com.app.a", seconds=600)
    seed_usage(user_id, at=utc(9, 13), app="com.app.b", seconds=300)

    response = client.get(URL, params={"from": utc(9, 0), "to": utc(10, 0), "group_by": "APP"})

    groups = response.json()["data"]["groups"]
    assert [group["app_package"] for group in groups] == ["com.app.a", "com.app.b"]
    assert [group["metrics"]["screen_seconds"] for group in groups] == [600, 300]


@pytest.mark.parametrize(
    "params",
    [
        {"from": utc(10, 0), "to": utc(9, 0)},
        {"from": utc(9, 0), "to": utc(9, 0)},
    ],
)
def test_rechaza_rango_invalido(client, params):
    assert client.get(URL, params=params).status_code == 422


def test_rechaza_rango_mayor_a_180_dias(client):
    params = {"from": utc(1, 0), "to": "2027-04-01T00:00:00Z"}

    assert client.get(URL, params=params).status_code == 422


def test_resumen_semanal(client, user_id):
    seed_timezone(user_id)
    for day in range(5, 12):  # 5..11 de octubre
        seed_usage(user_id, at=utc(day, 12), seconds=600)

    response = client.get(WEEKLY, params={"week_start": "2026-10-05"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert [item["day"]["logical_day"] for item in data["days"]] == [
        "2026-10-05", "2026-10-06", "2026-10-07", "2026-10-08",
        "2026-10-09", "2026-10-10", "2026-10-11",
    ]
    assert data["average_daily_seconds"] == 600.0
    assert data["previous_week_average_daily_seconds"] is None
    assert data["change_percent"] is None
    assert data["reason"] == "NO_BASELINE"


def test_resumen_semanal_rechaza_no_lunes(client):
    assert client.get(WEEKLY, params={"week_start": "2026-10-06"}).status_code == 422


def test_indicadores_del_piloto(client, user_id):
    seed_timezone(user_id)
    seed_usage(user_id, at=utc(9, 12), app="com.app.a", seconds=600, openings=2)
    seed_usage(user_id, at=utc(9, 13), app="com.app.a", seconds=300, openings=1)
    seed_intervention(user_id, at=utc(9, 12), state="IGNORED")
    seed_intervention(user_id, at=utc(9, 13), state="CANCELLED", postponements=1)

    response = client.get(PILOT, params={"from": utc(9, 0), "to": utc(10, 0)})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["by_app"][0]["app_package"] == "com.app.a"
    assert data["by_app"][0]["mean_session_seconds"] == 450.0
    assert data["ignored"] == 1
    assert data["cancelled"] == 1
    assert data["postponements"] == 1
    assert data["roulette_spins"] == 0


def test_exige_autenticacion_en_metrics():
    anonymous = TestClient(app)

    assert anonymous.get(URL, params={"from": utc(9, 0), "to": utc(10, 0)}).status_code == 401


def test_exige_autenticacion_en_semanal():
    anonymous = TestClient(app)

    assert anonymous.get(WEEKLY, params={"week_start": "2026-10-05"}).status_code == 401


def test_exige_autenticacion_en_piloto():
    anonymous = TestClient(app)

    assert anonymous.get(PILOT, params={"from": utc(9, 0), "to": utc(10, 0)}).status_code == 401
