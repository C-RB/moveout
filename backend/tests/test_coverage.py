import uuid

import pytest
from conftest import client_for, create_user
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.shared.database import engine

URL = "/api/v1/usage-coverage/events"


def event(**changes) -> dict:
    body = {
        "event_id": str(uuid.uuid4()),
        "occurred_at": "2026-10-09T15:00:00Z",
        "interval_start": "2026-10-09T14:00:00Z",
        "interval_end": "2026-10-09T14:30:00Z",
        "app_package": "com.app.ejemplo",
        "monitoring": "AVAILABLE",
        "config_version": 1,
    }
    return {**body, **changes}


def stored_events() -> int:
    with engine.connect() as connection:
        return connection.execute(text("SELECT count(*) FROM evento_cobertura")).scalar_one()


def test_acepta_un_intervalo(client):
    body = event(monitoring="UNAVAILABLE", reason="Sin permiso de uso")

    response = client.post(URL, json=body)

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["event_id"] == body["event_id"]
    assert data["status"] == "ACCEPTED"
    assert data["received_at"].endswith("Z")
    assert stored_events() == 1


def test_un_reintento_no_duplica_y_conserva_la_recepcion(client):
    body = event()
    first = client.post(URL, json=body).json()["data"]

    retry = client.post(URL, json=body).json()["data"]

    assert retry["status"] == "DUPLICATE"
    assert retry["received_at"] == first["received_at"]
    assert stored_events() == 1


def test_reutilizar_el_identificador_con_otro_contenido_es_conflicto(client):
    body = event()
    client.post(URL, json=body)

    response = client.post(URL, json={**body, "monitoring": "UNAVAILABLE"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_el_identificador_de_otra_persona_es_conflicto(client):
    body = event()
    client_for(create_user()).post(URL, json=body)

    response = client.post(URL, json=body)

    assert response.status_code == 409
    assert stored_events() == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"interval_end": "2026-10-09T14:00:00Z"},
        {"interval_end": "2026-10-09T13:00:00Z"},
        {"occurred_at": "2026-10-09T15:00:00-03:00"},
        {"occurred_at": 1791558000},
        {"occurred_at": "2026-10-09T15:00:00.1234567Z"},
        {"interval_start": "2026-10-09T14:00:00.1234567Z"},
        {"interval_end": "2026-10-09T14:30:00.1234567Z"},
        {"app_package": ""},
        {"app_package": "a" * 256},
        {"monitoring": "UNKNOWN"},
        {"reason": None},
        {"reason": "con\x00nulo"},
        {"config_version": "1"},
        {"config_version": 0},
        {"config_version": 2**31},
        {"otro_campo": True},
    ],
)
def test_rechaza_los_campos_invalidos(client, changes):
    response = client.post(URL, json=event(**changes))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert stored_events() == 0


def test_exige_autenticacion():
    assert TestClient(app).post(URL, json=event()).status_code == 401
