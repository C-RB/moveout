import uuid
from concurrent.futures import ThreadPoolExecutor

from conftest import client_for, create_intervention, create_user
from sqlalchemy import text

from app.shared.database import engine


def evento(**cambios) -> dict:
    cuerpo = {
        "event_id": str(uuid.uuid4()),
        "occurred_at": "2026-10-09T15:00:00Z",
        "channel": "NOTIFICATION",
        "outcome": "PRESENTED",
        "requested_level": "SUAVE",
        "applied_level": "SUAVE",
    }
    return {**cuerpo, **cambios}


def url(intervencion_id) -> str:
    return f"/api/v1/interventions/{intervencion_id}/delivery-events"


def eventos_guardados() -> int:
    with engine.connect() as conexion:
        return conexion.execute(text("SELECT count(*) FROM evento_entrega")).scalar_one()


def test_registra_el_evento_con_el_formato_del_contrato(client, user_id):
    intervencion = create_intervention(user_id)
    cuerpo = evento(reason="Sin permiso de superposición", outcome="FAILED", channel="OVERLAY")

    respuesta = client.post(url(intervencion), json=cuerpo)

    assert respuesta.status_code == 200
    datos = respuesta.json()["data"]
    assert datos["ack"]["event_id"] == cuerpo["event_id"]
    assert datos["ack"]["status"] == "ACCEPTED"
    assert datos["intervention_id"] == str(intervencion)
    assert datos["last_delivery_outcome"] == "FAILED"
    assert eventos_guardados() == 1


def test_el_reintento_identico_responde_duplicado_sin_guardar_otro(client, user_id):
    intervencion = create_intervention(user_id)
    cuerpo = evento()
    primera = client.post(url(intervencion), json=cuerpo).json()["data"]["ack"]

    reintento = client.post(url(intervencion), json=cuerpo)

    assert reintento.status_code == 200
    ack = reintento.json()["data"]["ack"]
    assert ack["status"] == "DUPLICATE"
    assert ack["received_at"] == primera["received_at"]
    assert eventos_guardados() == 1


def test_el_mismo_event_id_con_otro_contenido_es_conflicto(client, user_id):
    intervencion = create_intervention(user_id)
    cuerpo = evento()
    client.post(url(intervencion), json=cuerpo)

    respuesta = client.post(url(intervencion), json={**cuerpo, "outcome": "FAILED"})

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_el_event_id_de_otra_persona_es_conflicto_sin_revelar_su_evento(client, user_id):
    ajeno = create_user()
    cuerpo = evento()
    client_for(ajeno).post(url(create_intervention(ajeno)), json=cuerpo)

    respuesta = client.post(url(create_intervention(user_id)), json=cuerpo)

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert eventos_guardados() == 1


def test_una_intervencion_ajena_o_inexistente_responde_no_encontrado(client):
    ajena = create_intervention(create_user())

    for intervencion in (ajena, uuid.uuid4()):
        respuesta = client.post(url(intervencion), json=evento())
        assert respuesta.status_code == 404
        assert respuesta.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert eventos_guardados() == 0


def test_el_ultimo_desenlace_es_el_del_evento_que_ocurrio_mas_tarde(client, user_id):
    intervencion = create_intervention(user_id)
    client.post(url(intervencion), json=evento(occurred_at="2026-10-09T15:05:00Z", outcome="PRESENTED"))

    # Llega después, pero ocurrió antes: no cambia el último desenlace.
    atrasado = client.post(url(intervencion), json=evento(occurred_at="2026-10-09T15:01:00Z", outcome="FAILED"))

    assert atrasado.json()["data"]["last_delivery_outcome"] == "PRESENTED"
    assert eventos_guardados() == 2


def test_rechaza_cuerpos_invalidos(client, user_id):
    intervencion = create_intervention(user_id)
    invalidos = [
        evento(channel="SMS"),
        evento(outcome="DONE"),
        evento(requested_level="ALTO"),
        evento(applied_level=None),
        evento(reason=None),
        evento(occurred_at="2026-10-09T15:00:00-03:00"),
        evento(event_id="no-es-uuid"),
        {**evento(), "extra": 1},
    ]

    for cuerpo in invalidos:
        respuesta = client.post(url(intervencion), json=cuerpo)
        assert respuesta.status_code == 422, cuerpo
        assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"
    assert eventos_guardados() == 0


def test_exige_autenticacion(user_id):
    from fastapi.testclient import TestClient

    from app.main import app

    respuesta = TestClient(app).post(url(create_intervention(user_id)), json=evento())

    assert respuesta.status_code == 401


def test_envios_simultaneos_del_mismo_evento_guardan_uno_solo(client, user_id):
    intervencion = create_intervention(user_id)
    cuerpo = evento()

    with ThreadPoolExecutor(max_workers=6) as pool:
        respuestas = list(pool.map(lambda _: client.post(url(intervencion), json=cuerpo), range(6)))

    estados = sorted(r.json()["data"]["ack"]["status"] for r in respuestas)
    assert estados == ["ACCEPTED"] + ["DUPLICATE"] * 5
    assert eventos_guardados() == 1
