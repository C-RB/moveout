import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.shared.database import engine

URL = "/api/v1/me/privacy-requests"


def body(**changes) -> dict:
    values = {
        "operation_id": str(uuid.uuid4()),
        "type": "ACCESS",
    }
    return {**values, **changes}


def stored_requests() -> int:
    with engine.connect() as connection:
        return connection.execute(text("SELECT count(*) FROM solicitud_privacidad")).scalar_one()


def code_of(response) -> str:
    return response.json()["error"]["code"]


def test_crea_una_solicitud_en_estado_recibido(client):
    response = client.post(URL, json=body())

    assert response.status_code == 202
    request = response.json()["data"]
    assert request["type"] == "ACCESS"
    assert request["status"] == "RECEIVED"
    assert request["completed_at"] is None
    assert request["result"] is None
    assert request["requested_at"].endswith("Z")
    assert stored_requests() == 1


def test_crea_una_rectificacion_con_cambios(client):
    response = client.post(
        URL,
        json=body(type="RECTIFICATION", changes={"email": "nuevo@ejemplo.cl", "name": "Nuevo"}),
    )

    assert response.status_code == 202
    assert response.json()["data"]["type"] == "RECTIFICATION"


def test_un_reintento_devuelve_la_misma_solicitud(client):
    request = body()

    first = client.post(URL, json=request)
    retry = client.post(URL, json=request)

    assert (first.status_code, retry.status_code) == (202, 202)
    assert retry.json() == first.json()
    assert stored_requests() == 1


def test_reutilizar_el_operation_id_con_otro_contenido_es_conflicto(client):
    request = body()
    client.post(URL, json=request)

    response = client.post(URL, json={**request, "type": "ERASURE"})

    assert response.status_code == 409
    assert code_of(response) == "INVALID_STATE"
    assert stored_requests() == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"type": "DESCONOCIDO"},
        {"type": "RECTIFICATION"},
        {"type": "RECTIFICATION", "changes": {}},
        {"type": "RECTIFICATION", "changes": {"email": "   "}},
        {"type": "ACCESS", "changes": {"name": "Nuevo"}},
        {"operation_id": "no-es-uuid"},
        {"otro_campo": True},
    ],
)
def test_rechaza_las_solicitudes_invalidas(client, changes):
    response = client.post(URL, json=body(**changes))

    assert response.status_code == 422
    assert code_of(response) == "VALIDATION_ERROR"
    assert stored_requests() == 0


def test_exige_autenticacion_al_crear():
    anonymous = TestClient(app)

    assert anonymous.post(URL, json=body()).status_code == 401
