import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import app, client_for, create_intervention, create_rule, create_user, run
from app.modules.roulette.application import spin_service
from app.shared.database import engine

OCCURRED_AT = "2026-10-09T15:00:00Z"
ACTIVITY_VALUE = 6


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
