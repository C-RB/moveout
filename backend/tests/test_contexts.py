import uuid

import pytest
from conftest import client_for, conceder_ubicacion, create_user
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.shared.database import engine

URL = "/api/v1/contexts"
ACTIVE_URL = "/api/v1/me/active-context"
EVENTS_URL = "/api/v1/me/active-context/events"


def body(**changes) -> dict:
    values = {
        "operation_id": str(uuid.uuid4()),
        "name": "Casa",
        "icon": "home",
        "location": None,
        "auto_activation": False,
        "allowed_activity_types": ["ESTIRAMIENTO"],
    }
    return {**values, **changes}


def event(**changes) -> dict:
    values = {
        "event_id": str(uuid.uuid4()),
        "occurred_at": "2026-10-09T15:00:00Z",
        "context_id": None,
        "source": "MANUAL",
    }
    return {**values, **changes}


def stored_contexts() -> int:
    with engine.connect() as connection:
        return connection.execute(text("SELECT count(*) FROM contexto")).scalar_one()


def code_of(response) -> str:
    return response.json()["error"]["code"]


def create(client, **changes) -> dict:
    response = client.post(URL, json=body(**changes))
    assert response.status_code == 201, response.json()
    return response.json()["data"]


def test_crea_un_contexto_con_el_formato_del_contrato(client):
    response = client.post(URL, json=body())

    assert response.status_code == 201
    context = response.json()["data"]
    assert context["name"] == "Casa"
    assert context["icon"] == "home"
    assert context["location"] is None
    assert context["auto_activation"] is False
    assert context["allowed_activity_types"] == ["ESTIRAMIENTO"]
    assert context["version"] == 1
    assert context["updated_at"].endswith("Z")
    assert "user_id" not in context


def test_crea_un_contexto_con_ubicacion(con_ubicacion, client):
    response = client.post(
        URL,
        json=body(
            auto_activation=True,
            location={"latitude": -38.73, "longitude": -72.59, "radius_meters": 100},
        ),
    )

    assert response.status_code == 201
    assert response.json()["data"]["location"] == {
        "latitude": -38.73,
        "longitude": -72.59,
        "radius_meters": 100,
    }
    assert response.json()["data"]["auto_activation"] is True


def test_un_reintento_devuelve_el_mismo_contexto(client):
    request = body()

    first = client.post(URL, json=request)
    retry = client.post(URL, json=request)

    assert (first.status_code, retry.status_code) == (201, 200)
    assert retry.json() == first.json()
    assert stored_contexts() == 1


def test_reutilizar_el_operation_id_con_otro_contenido_es_conflicto(client):
    request = body()
    client.post(URL, json=request)

    response = client.post(URL, json={**request, "name": "Oficina"})

    assert response.status_code == 409
    assert code_of(response) == "IDEMPOTENCY_CONFLICT"
    assert stored_contexts() == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"name": ""},
        {"name": "   "},
        {"icon": ""},
        {"allowed_activity_types": []},
        {"allowed_activity_types": ["ESTIRAMIENTO", "ESTIRAMIENTO"]},
        {"allowed_activity_types": ["DESCONOCIDO"]},
        {"auto_activation": True, "location": None},
        {"location": {"latitude": 91, "longitude": 0, "radius_meters": 10}},
        {"location": {"latitude": 0, "longitude": -181, "radius_meters": 10}},
        {"location": {"latitude": 0, "longitude": 0, "radius_meters": 0}},
        {"location": {"latitude": "0", "longitude": 0, "radius_meters": 10}},
        {"operation_id": "no-es-uuid"},
        {"otro_campo": True},
    ],
)
def test_rechaza_los_campos_invalidos_al_crear(client, changes):
    response = client.post(URL, json=body(**changes))

    assert response.status_code == 422
    assert code_of(response) == "VALIDATION_ERROR"
    assert stored_contexts() == 0


def test_lista_los_contextos_por_nombre(client):
    for name in ("Casa", "Trabajo", "Universidad"):
        create(client, name=name)

    first = client.get(URL, params={"limit": 2}).json()
    cursor = first["pagination"]["next_cursor"]
    second = client.get(URL, params={"limit": 2, "cursor": cursor}).json()

    names = [item["name"] for item in first["data"] + second["data"]]
    assert names == ["Casa", "Trabajo", "Universidad"]
    assert second["pagination"] == {"next_cursor": None, "has_more": False}


def test_un_cursor_invalido_es_400(client):
    response = client.get(URL, params={"cursor": "no-es-un-cursor"})

    assert response.status_code == 400
    assert code_of(response) == "INVALID_CURSOR"


def test_los_contextos_ajenos_no_se_ven(client, user_id):
    foreign = create(client_for(create_user()))
    own = create(client)

    data = client.get(URL).json()["data"]

    assert [item["id"] for item in data] == [own["id"]]
    assert foreign["id"] not in [item["id"] for item in data]


def test_patch_actualiza_y_sube_la_version(client):
    context = create(client)

    response = client.patch(f"{URL}/{context['id']}", json={"name": "Oficina"}, headers={"If-Match": '"1"'})

    assert response.status_code == 200
    updated = response.json()["data"]
    assert updated["name"] == "Oficina"
    assert updated["icon"] == "home"
    assert updated["version"] == 2


def test_patch_cambia_la_ubicacion(con_ubicacion, client):
    context = create(client, auto_activation=True, location={"latitude": 1, "longitude": 2, "radius_meters": 10})

    response = client.patch(
        f"{URL}/{context['id']}",
        json={"location": {"latitude": -38.73, "longitude": -72.59, "radius_meters": 50}},
        headers={"If-Match": '"1"'},
    )

    assert response.status_code == 200
    assert response.json()["data"]["location"]["radius_meters"] == 50


def test_patch_parcial_no_toca_lo_omitido(con_ubicacion, client):
    context = create(client, auto_activation=True, location={"latitude": 1, "longitude": 2, "radius_meters": 10})

    response = client.patch(f"{URL}/{context['id']}", json={"icon": "work"}, headers={"If-Match": '"1"'})

    assert response.status_code == 200
    updated = response.json()["data"]
    assert (updated["name"], updated["auto_activation"]) == ("Casa", True)
    assert updated["location"] == {"latitude": 1, "longitude": 2, "radius_meters": 10}


def test_patch_con_version_vieja_es_412(client):
    context = create(client)

    response = client.patch(f"{URL}/{context['id']}", json={"name": "X"}, headers={"If-Match": '"7"'})

    assert response.status_code == 412
    assert code_of(response) == "VERSION_CONFLICT"


def test_patch_de_un_contexto_ajeno_o_inexistente_es_412(client):
    foreign = create(client_for(create_user()))

    for context_id in (foreign["id"], uuid.uuid4()):
        response = client.patch(f"{URL}/{context_id}", json={"name": "X"}, headers={"If-Match": '"1"'})
        assert response.status_code == 412


def test_patch_rechaza_dejar_auto_sin_ubicacion(con_ubicacion, client):
    context = create(client, auto_activation=True, location={"latitude": 1, "longitude": 2, "radius_meters": 10})

    response = client.patch(f"{URL}/{context['id']}", json={"location": None}, headers={"If-Match": '"1"'})

    assert response.status_code == 422


def test_patch_vacio_es_422(client):
    context = create(client)

    response = client.patch(f"{URL}/{context['id']}", json={}, headers={"If-Match": '"1"'})

    assert response.status_code == 422


def test_delete_elimina_el_contexto(client):
    context = create(client)

    response = client.delete(f"{URL}/{context['id']}", headers={"If-Match": '"1"'})

    assert response.status_code == 204
    assert stored_contexts() == 0


def test_delete_con_version_vieja_es_412(client):
    context = create(client)

    response = client.delete(f"{URL}/{context['id']}", headers={"If-Match": '"3"'})

    assert response.status_code == 412
    assert stored_contexts() == 1


def test_sin_autenticacion_no_pasa():
    anonymous = TestClient(app)

    assert anonymous.get(URL).status_code == 401
    assert anonymous.post(URL, json=body()).status_code == 401
    assert anonymous.get(ACTIVE_URL).status_code == 401
    assert anonymous.post(EVENTS_URL, json=event()).status_code == 401


def test_el_contexto_activo_empieza_vacio(client):
    response = client.get(ACTIVE_URL)

    assert response.status_code == 200
    assert response.json()["data"] == {"context_id": None, "source": None, "occurred_at": None}


def test_registra_una_seleccion_manual(client):
    context = create(client)

    response = client.post(EVENTS_URL, json=event(context_id=context["id"], source="MANUAL"))

    assert response.status_code == 200
    ack = response.json()["data"]
    assert ack["status"] == "ACCEPTED"
    assert ack["received_at"].endswith("Z")

    active = client.get(ACTIVE_URL).json()["data"]
    assert active["context_id"] == context["id"]
    assert active["source"] == "MANUAL"


def test_limpiar_la_seleccion_con_contexto_nulo(client):
    context = create(client)
    client.post(EVENTS_URL, json=event(context_id=context["id"], source="MANUAL"))

    response = client.post(EVENTS_URL, json=event(context_id=None, source="MANUAL"))

    assert response.status_code == 200
    assert client.get(ACTIVE_URL).json()["data"]["context_id"] is None


def test_un_reintento_devuelve_duplicate(client):
    context = create(client)
    request = event(context_id=context["id"], source="MANUAL")
    first = client.post(EVENTS_URL, json=request).json()["data"]

    retry = client.post(EVENTS_URL, json=request).json()["data"]

    assert retry["status"] == "DUPLICATE"
    assert retry["received_at"] == first["received_at"]


def test_reutilizar_el_event_id_con_otro_contenido_es_conflicto(client):
    context = create(client)
    request = event(context_id=context["id"], source="MANUAL")
    client.post(EVENTS_URL, json=request)

    response = client.post(EVENTS_URL, json={**request, "occurred_at": "2026-10-09T16:00:00Z"})

    assert response.status_code == 409
    assert code_of(response) == "IDEMPOTENCY_CONFLICT"


def test_location_exige_contexto_propio_con_auto_activacion(con_ubicacion, client, user_id):
    manual = create(client)  # auto_activation=False
    automatic = create(client, auto_activation=True, location={"latitude": 1, "longitude": 2, "radius_meters": 10})
    otro = create_user()
    conceder_ubicacion(otro)
    foreign = create(client_for(otro), auto_activation=True, location={"latitude": 1, "longitude": 2, "radius_meters": 10})

    assert client.post(EVENTS_URL, json=event(context_id=automatic["id"], source="LOCATION")).status_code == 200
    assert client.post(EVENTS_URL, json=event(context_id=manual["id"], source="LOCATION")).status_code == 409
    assert code_of(client.post(EVENTS_URL, json=event(context_id=foreign["id"], source="LOCATION"))) == "VALIDATION_ERROR"
    assert client.post(EVENTS_URL, json=event(context_id=None, source="LOCATION")).status_code == 422


def test_un_evento_atrasado_no_reemplaza_la_seleccion_posterior(client):
    context_a = create(client, name="A")
    context_b = create(client, name="B")
    client.post(EVENTS_URL, json=event(event_id=str(uuid.uuid4()), occurred_at="2026-10-09T15:00:00Z", context_id=context_b["id"], source="MANUAL"))

    late = client.post(
        EVENTS_URL,
        json=event(event_id=str(uuid.uuid4()), occurred_at="2026-10-09T14:00:00Z", context_id=context_a["id"], source="MANUAL"),
    )

    assert late.status_code == 200
    assert late.json()["data"]["status"] == "ACCEPTED"
    assert client.get(ACTIVE_URL).json()["data"]["context_id"] == context_b["id"]
