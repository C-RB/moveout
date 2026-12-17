import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import app, client_for, create_intervention, create_rule, create_user, run
from app.modules.roulette.application import spin_service
from app.shared.database import engine
from app.shared.logical_day import calcular_dia_logico

OCCURRED_AT = "2026-10-09T15:00:00Z"
ACTIVITY_VALUE, PRIZE_VALUE = 6, 0


@pytest.fixture
def draws(monkeypatch):
    """Fija el valor sorteado; por defecto sale una actividad."""
    values = []
    monkeypatch.setattr(
        spin_service.secrets, "randbelow", lambda size: values.pop(0) if values else ACTIVITY_VALUE
    )
    return values


def new_spin(client: TestClient, intervention_id: uuid.UUID) -> dict:
    response = client.post(
        f"/api/v1/interventions/{intervention_id}/roulette/spins",
        json={"event_id": str(uuid.uuid4()), "occurred_at": OCCURRED_AT},
    )
    return response.json()["data"]["spin"]


def accept(client: TestClient, spin_id: str, event_id: uuid.UUID | None = None):
    body = {"event_id": str(event_id or uuid.uuid4()), "occurred_at": OCCURRED_AT}
    return client.post(f"/api/v1/roulette/spins/{spin_id}/accept", json=body)


def scalar(statement: str, **values):
    with engine.connect() as connection:
        return connection.execute(text(statement), values).scalar_one()


def intervention_state(intervention_id: uuid.UUID) -> str:
    return scalar("SELECT estado_intervencion FROM intervencion WHERE intervencion_id = :id", id=intervention_id)


def test_acepta_una_actividad_sin_conceder_minutos(client, user_id, draws):
    rule_id = create_rule(user_id)
    intervention_id = create_intervention(user_id, (rule_id,))
    spin = new_spin(client, intervention_id)
    event_id = uuid.uuid4()

    response = accept(client, spin["id"], event_id)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["ack"]["event_id"] == str(event_id)
    assert data["ack"]["status"] == "ACCEPTED"
    assert data["spin"] == {**spin, "accepted": True}
    decision = {"granted": False, "reason": "NOT_ELIGIBLE", "reward": None}
    assert data["reward_decision"] == decision
    intervention = data["intervention"]
    assert {key: intervention[key] for key in ("id", "app_package", "matched_rule_ids", "state")} == {
        "id": str(intervention_id),
        "app_package": "com.app.ejemplo",
        "matched_rule_ids": [str(rule_id)],
        "state": "PAUSE_ACCEPTED",
    }
    assert intervention["reward_decisions"] == [decision]
    assert intervention_state(intervention_id) == "PAUSE_ACCEPTED"
    assert scalar("SELECT count(*) FROM recompensa") == 0


def test_la_intervencion_trae_todos_los_campos_del_contrato(client, user_id, draws):
    spin = new_spin(client, create_intervention(user_id))

    intervention = accept(client, spin["id"]).json()["data"]["intervention"]

    assert set(intervention) == {
        "id", "usage_event_id", "app_package", "matched_rule_ids", "daily_limit_triggered",
        "requested_level", "applied_level", "state", "postponements", "resume_at", "limited_until",
        "created_at", "reward_decisions",
    }
    assert (intervention["requested_level"], intervention["postponements"], intervention["resume_at"]) == (
        "SUAVE", 0, None
    )


def test_no_acepta_un_giro_descartado(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    first = new_spin(client, intervention_id)
    new_spin(client, intervention_id)

    response = accept(client, first["id"])

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATE"
    assert intervention_state(intervention_id) == "PENDING"


def test_no_acepta_dos_veces_el_mismo_giro(client, user_id, draws):
    spin = new_spin(client, create_intervention(user_id))
    accept(client, spin["id"])

    response = accept(client, spin["id"])

    assert response.status_code == 409
    assert scalar("SELECT count(*) FROM decision_recompensa") == 1


def test_no_acepta_si_la_intervencion_ya_se_cerro(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    spin = new_spin(client, intervention_id)
    run("UPDATE intervencion SET estado_intervencion = 'IGNORED' WHERE intervencion_id = :id", id=intervention_id)

    assert accept(client, spin["id"]).status_code == 409


def test_giro_ajeno_o_inexistente_responde_404(client, user_id, draws):
    other = create_user()
    foreign = new_spin(client_for(other), create_intervention(other))

    for spin_id in (foreign["id"], str(uuid.uuid4())):
        response = accept(client, spin_id)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert scalar("SELECT count(*) FROM decision_recompensa") == 0


@pytest.mark.parametrize("body", [
    {"occurred_at": OCCURRED_AT},
    {"event_id": str(uuid.uuid4())},
    {"event_id": str(uuid.uuid4()), "occurred_at": OCCURRED_AT, "minutes": 10},
])
def test_rechaza_un_cuerpo_invalido(client, user_id, draws, body):
    spin = new_spin(client, create_intervention(user_id))

    response = client.post(f"/api/v1/roulette/spins/{spin['id']}/accept", json=body)

    assert response.status_code == 422


def test_aceptar_sin_token_responde_401():
    response = TestClient(app).post(f"/api/v1/roulette/spins/{uuid.uuid4()}/accept", json={})

    assert response.status_code == 401


# --- Premio de tiempo (TIME_PRIZE) con el cupo diario compartido ---

def today() -> str:
    # Sin configuración guardada rige America/Santiago con reinicio 00:00.
    now = datetime.now(timezone.utc)
    return calcular_dia_logico(now, "America/Santiago", time(0, 0)).logical_day.isoformat()


def accept_prize(client: TestClient, user_id: uuid.UUID, draws: list) -> dict:
    draws.append(PRIZE_VALUE)
    spin = new_spin(client, create_intervention(user_id))
    return accept(client, spin["id"]).json()["data"]


def test_concede_5_minutos_dentro_del_cupo(client, user_id, draws):
    draws.append(PRIZE_VALUE)
    intervention_id = create_intervention(user_id)
    spin = new_spin(client, intervention_id)
    event_id = uuid.uuid4()

    response = accept(client, spin["id"], event_id)

    assert response.status_code == 200
    data = response.json()["data"]
    decision = data["reward_decision"]
    reward = decision["reward"]
    assert (decision["granted"], decision["reason"]) == (True, "GRANTED")
    assert {key: reward[key] for key in ("source", "source_id", "logical_day", "minutes")} == {
        "source": "RULETA",
        "source_id": spin["id"],
        "logical_day": today(),
        "minutes": 5,
    }
    assert data["spin"]["accepted"] is True
    assert data["intervention"]["state"] == "PRIZE_ACCEPTED"
    assert data["intervention"]["reward_decisions"] == [decision]
    assert scalar("SELECT operacion_id FROM recompensa WHERE recompensa_id = :id", id=reward["id"]) == event_id


def test_el_tercer_giro_concede_10_minutos_como_una_concesion(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    draws.extend([ACTIVITY_VALUE, ACTIVITY_VALUE, PRIZE_VALUE])
    for _ in range(3):
        spin = new_spin(client, intervention_id)

    reward = accept(client, spin["id"]).json()["data"]["reward_decision"]["reward"]

    assert (spin["index"], spin["multiplier"], reward["minutes"]) == (3, 2, 10)
    state = client.get("/api/v1/me/rules-state").json()["data"]
    assert (state["extra_minutes"], state["extension_count"]) == (10, 1)


def test_sin_cupo_responde_daily_cap_y_no_crea_recompensa(client, user_id, draws):
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base, max_extensiones_diarias) VALUES (:user, 60, 0)",
        user=user_id,
    )
    draws.append(PRIZE_VALUE)
    intervention_id = create_intervention(user_id)
    spin = new_spin(client, intervention_id)

    response = accept(client, spin["id"])

    assert response.status_code == 200
    data = response.json()["data"]
    decision = {"granted": False, "reason": "DAILY_CAP", "reward": None}
    assert data["reward_decision"] == decision
    assert data["spin"]["accepted"] is False
    assert data["intervention"]["state"] == "PENDING"
    assert data["intervention"]["reward_decisions"] == [decision]
    assert scalar("SELECT count(*) FROM recompensa") == 0


def test_ruleta_y_cupo_comparten_el_maximo_diario(client, user_id, draws):
    first = accept_prize(client, user_id, draws)
    second = accept_prize(client, user_id, draws)

    third = accept_prize(client, user_id, draws)

    assert [d["reward_decision"]["reason"] for d in (first, second, third)] == ["GRANTED", "GRANTED", "DAILY_CAP"]
    assert scalar("SELECT count(*) FROM recompensa") == 2


def test_un_premio_rechazado_no_se_puede_volver_a_aceptar(client, user_id, draws):
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base, max_extensiones_diarias) VALUES (:user, 60, 0)",
        user=user_id,
    )
    draws.append(PRIZE_VALUE)
    spin = new_spin(client, create_intervention(user_id))
    accept(client, spin["id"])

    response = accept(client, spin["id"])

    assert response.status_code == 409
    assert scalar("SELECT count(*) FROM decision_recompensa") == 1


def test_tras_daily_cap_se_puede_volver_a_girar(client, user_id, draws):
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base, max_extensiones_diarias) VALUES (:user, 60, 0)",
        user=user_id,
    )
    intervention_id = create_intervention(user_id)
    draws.append(PRIZE_VALUE)
    accept(client, new_spin(client, intervention_id)["id"])

    spin = new_spin(client, intervention_id)
    data = accept(client, spin["id"]).json()["data"]

    assert (spin["index"], data["intervention"]["state"]) == (2, "PAUSE_ACCEPTED")
    assert [d["reason"] for d in data["intervention"]["reward_decisions"]] == ["DAILY_CAP", "NOT_ELIGIBLE"]


# --- Idempotencia y concurrencia ---

def test_un_reintento_de_actividad_devuelve_la_decision_original(client, user_id, draws):
    spin = new_spin(client, create_intervention(user_id))
    event_id = uuid.uuid4()
    first = accept(client, spin["id"], event_id).json()["data"]

    response = accept(client, spin["id"], event_id)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["ack"] == {**first["ack"], "status": "DUPLICATE"}
    assert {key: data[key] for key in ("spin", "reward_decision", "intervention")} == {
        key: first[key] for key in ("spin", "reward_decision", "intervention")
    }
    assert scalar("SELECT count(*) FROM decision_recompensa") == 1


def test_un_reintento_de_premio_no_duplica_minutos(client, user_id, draws):
    draws.append(PRIZE_VALUE)
    spin = new_spin(client, create_intervention(user_id))
    event_id = uuid.uuid4()
    first = accept(client, spin["id"], event_id).json()["data"]
    # Otro premio agota el cupo: el reintento igual devuelve la concesión original.
    accept_prize(client, user_id, draws)

    data = accept(client, spin["id"], event_id).json()["data"]

    assert data["reward_decision"] == first["reward_decision"]
    assert data["reward_decision"]["granted"] is True
    assert scalar("SELECT count(*) FROM recompensa WHERE giro_ruleta_id = :id", id=spin["id"]) == 1
    assert client.get("/api/v1/me/rules-state").json()["data"]["extra_minutes"] == 10


def test_un_reintento_de_daily_cap_devuelve_la_decision_original(client, user_id, draws):
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base, max_extensiones_diarias) VALUES (:user, 60, 0)",
        user=user_id,
    )
    draws.append(PRIZE_VALUE)
    spin = new_spin(client, create_intervention(user_id))
    event_id = uuid.uuid4()
    accept(client, spin["id"], event_id)
    run("UPDATE limite_diario SET max_extensiones_diarias = 5 WHERE usuario_id = :user", user=user_id)

    data = accept(client, spin["id"], event_id).json()["data"]

    assert data["ack"]["status"] == "DUPLICATE"
    assert data["reward_decision"] == {"granted": False, "reason": "DAILY_CAP", "reward": None}
    assert scalar("SELECT count(*) FROM recompensa") == 0


def test_reusar_el_event_id_con_otro_giro_responde_409(client, user_id, draws):
    event_id = uuid.uuid4()
    accept(client, new_spin(client, create_intervention(user_id))["id"], event_id)
    other = new_spin(client, create_intervention(user_id))

    response = accept(client, other["id"], event_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_reusar_el_event_id_con_otro_occurred_at_responde_409(client, user_id, draws):
    spin = new_spin(client, create_intervention(user_id))
    event_id = uuid.uuid4()
    accept(client, spin["id"], event_id)

    response = client.post(
        f"/api/v1/roulette/spins/{spin['id']}/accept",
        json={"event_id": str(event_id), "occurred_at": "2026-10-09T16:00:00Z"},
    )

    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_el_event_id_del_giro_no_sirve_para_aceptar(client, user_id, draws):
    event_id = uuid.uuid4()
    response = client.post(
        f"/api/v1/interventions/{create_intervention(user_id)}/roulette/spins",
        json={"event_id": str(event_id), "occurred_at": OCCURRED_AT},
    )

    response = accept(client, response.json()["data"]["spin"]["id"], event_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert scalar("SELECT count(*) FROM decision_recompensa") == 0


def test_dos_aceptaciones_simultaneas_conceden_una_sola_vez(user_id, draws):
    draws.append(PRIZE_VALUE)
    spin = new_spin(client_for(user_id), create_intervention(user_id))

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: accept(client_for(user_id), spin["id"]), range(2)))

    assert sorted(response.status_code for response in responses) == [200, 409]
    assert scalar("SELECT count(*) FROM recompensa") == 1
    assert scalar("SELECT count(*) FROM decision_recompensa") == 1
