import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from conftest import app, client_for, create_intervention, create_user, run
from app.modules.roulette.application import spin_service
from app.shared.database import engine

OCCURRED_AT = "2026-10-09T15:00:00Z"


def url(intervention_id: uuid.UUID) -> str:
    return f"/api/v1/interventions/{intervention_id}/roulette/spins"


def spin(client: TestClient, intervention_id: uuid.UUID, event_id: uuid.UUID | None = None):
    body = {"event_id": str(event_id or uuid.uuid4()), "occurred_at": OCCURRED_AT}
    return client.post(url(intervention_id), json=body)


def stored_spins(intervention_id: uuid.UUID) -> list[tuple[int, bool, bool]]:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                """SELECT numero_giro, aceptado, descartado FROM giro_ruleta
                    WHERE intervencion_id = :id ORDER BY numero_giro"""
            ),
            {"id": intervention_id},
        )
        return [tuple(row) for row in rows]


@pytest.fixture
def draws(monkeypatch):
    """Fija el valor sorteado: 0..5 es TIME_PRIZE y 6 es la primera pausa."""
    values = []
    monkeypatch.setattr(spin_service.secrets, "randbelow", lambda size: values.pop(0) if values else 6)
    return values


def test_crea_el_primer_giro_como_en_el_contrato(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    event_id = uuid.uuid4()
    draws.append(0)

    response = spin(client, intervention_id, event_id)

    assert response.status_code == 201
    data = response.json()["data"]
    spin_out, ack = data["spin"], data["ack"]
    assert {key: spin_out[key] for key in spin_out if key not in ("id", "validated_at")} == {
        "intervention_id": str(intervention_id),
        "index": 1,
        "multiplier": 1,
        "outcome": "TIME_PRIZE",
        "pause_type": None,
        "minutes": 5,
        "occurred_at": OCCURRED_AT,
        "accepted": False,
        "prize_probability": 0.02,
    }
    assert ack == {"event_id": str(event_id), "status": "ACCEPTED", "received_at": spin_out["validated_at"]}


def test_un_giro_de_actividad_trae_el_tipo_de_pausa(client, user_id, draws):
    draws.append(6)

    spin_out = spin(client, create_intervention(user_id)).json()["data"]["spin"]

    assert (spin_out["outcome"], spin_out["pause_type"], spin_out["minutes"]) == (
        "ACTIVITY", "ESTIRAMIENTO_RAPIDO", None
    )


def test_crea_los_giros_1_2_y_3_con_el_multiplicador_correcto(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    draws.extend([0, 0, 0])

    spins = [spin(client, intervention_id).json()["data"]["spin"] for _ in range(3)]

    assert [(s["index"], s["multiplier"], s["minutes"]) for s in spins] == [(1, 1, 5), (2, 1, 5), (3, 2, 10)]


def test_el_cuarto_giro_responde_409(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    for _ in range(3):
        spin(client, intervention_id)

    response = spin(client, intervention_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SPIN_LIMIT_REACHED"
    assert len(stored_spins(intervention_id)) == 3


def test_un_giro_nuevo_descarta_el_anterior(client, user_id, draws):
    intervention_id = create_intervention(user_id)

    spin(client, intervention_id)
    spin(client, intervention_id)

    assert stored_spins(intervention_id) == [(1, False, True), (2, False, False)]


def test_cada_intervencion_cuenta_sus_propios_giros(client, user_id, draws):
    first, second = create_intervention(user_id), create_intervention(user_id)
    spin(client, first)
    spin(client, first)

    assert spin(client, second).json()["data"]["spin"]["index"] == 1


@pytest.mark.parametrize("state", ["PAUSE_ACCEPTED", "PRIZE_ACCEPTED", "IGNORED", "CANCELLED"])
def test_no_gira_en_una_intervencion_cerrada(client, user_id, draws, state):
    intervention_id = create_intervention(user_id)
    run("UPDATE intervencion SET estado_intervencion = :state WHERE intervencion_id = :id", state=state, id=intervention_id)

    response = spin(client, intervention_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATE"
    assert stored_spins(intervention_id) == []


def test_intervencion_ajena_o_inexistente_responde_404(client, user_id, draws):
    foreign = create_intervention(create_user())

    for intervention_id in (foreign, uuid.uuid4()):
        response = spin(client, intervention_id)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert stored_spins(foreign) == []


@pytest.mark.parametrize("body", [
    {"occurred_at": OCCURRED_AT},
    {"event_id": "no-es-uuid", "occurred_at": OCCURRED_AT},
    {"event_id": str(uuid.uuid4())},
    {"event_id": str(uuid.uuid4()), "occurred_at": "2026-10-09T15:00:00-03:00"},
    {"event_id": str(uuid.uuid4()), "occurred_at": OCCURRED_AT, "outcome": "TIME_PRIZE"},
    {"event_id": str(uuid.uuid4()), "occurred_at": OCCURRED_AT, "multiplier": 2},
])
def test_rechaza_un_cuerpo_invalido_o_con_resultado_del_cliente(client, user_id, body):
    intervention_id = create_intervention(user_id)

    response = client.post(url(intervention_id), json=body)

    assert response.status_code == 422
    assert stored_spins(intervention_id) == []


def test_giro_sin_token_responde_401(user_id):
    response = TestClient(app).post(url(create_intervention(user_id)), json={})

    assert response.status_code == 401


# --- Idempotencia por event_id ---

def test_un_reintento_devuelve_el_mismo_giro_sin_consumir_otro(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    event_id = uuid.uuid4()
    first = spin(client, intervention_id, event_id).json()["data"]

    response = spin(client, intervention_id, event_id)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["spin"] == first["spin"]
    assert data["ack"] == {**first["ack"], "status": "DUPLICATE"}
    assert stored_spins(intervention_id) == [(1, False, False)]


def test_un_reintento_tras_el_tercer_giro_no_responde_409(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    event_id = uuid.uuid4()
    spin(client, intervention_id)
    spin(client, intervention_id)
    third = spin(client, intervention_id, event_id).json()["data"]["spin"]

    response = spin(client, intervention_id, event_id)

    assert response.status_code == 200
    assert response.json()["data"]["spin"]["id"] == third["id"]


def test_un_reintento_de_un_giro_descartado_lo_devuelve_tal_cual(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    event_id = uuid.uuid4()
    first = spin(client, intervention_id, event_id).json()["data"]["spin"]
    spin(client, intervention_id)

    response = spin(client, intervention_id, event_id)

    assert response.json()["data"]["spin"]["id"] == first["id"]
    assert len(stored_spins(intervention_id)) == 2


def test_reusar_el_event_id_con_otra_intervencion_responde_409(client, user_id, draws):
    event_id = uuid.uuid4()
    spin(client, create_intervention(user_id), event_id)
    other = create_intervention(user_id)

    response = spin(client, other, event_id)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert stored_spins(other) == []


def test_reusar_el_event_id_con_otro_occurred_at_responde_409(client, user_id, draws):
    intervention_id = create_intervention(user_id)
    event_id = uuid.uuid4()
    spin(client, intervention_id, event_id)

    response = client.post(
        url(intervention_id), json={"event_id": str(event_id), "occurred_at": "2026-10-09T16:00:00Z"}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_el_mismo_event_id_de_otra_persona_no_choca(client, user_id, draws):
    event_id = uuid.uuid4()
    other = create_user()
    spin(client_for(other), create_intervention(other), event_id)

    assert spin(client, create_intervention(user_id), event_id).status_code == 201
