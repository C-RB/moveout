import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from conftest import client_for, create_context, create_exercise, create_user, run
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.shared.database import engine

URL = "/api/v1/pauses"
RANGE = {"from": "2026-10-01T00:00:00Z", "to": "2026-11-01T00:00:00Z"}


def exercise_of_type(name: str, pause_type: str = "ESTIRAMIENTO_RAPIDO", camera: bool = False, **options):
    exercise_id = create_exercise(name, **options)
    run("INSERT INTO ejercicio_tipo_pausa (ejercicio_id, tipo_pausa) VALUES (:id, :type)", id=exercise_id, type=pause_type)
    run("UPDATE ejercicio SET requiere_camara = :camera WHERE ejercicio_id = :id", id=exercise_id, camera=camera)
    return exercise_id


def body(**changes) -> dict:
    values = {
        "operation_id": str(uuid.uuid4()),
        "local_pause_id": str(uuid.uuid4()),
        "occurred_at": "2026-10-09T15:00:00Z",
        "context_id": None,
        "verification_method": "MANUAL",
        "config_version": 1,
        **changes,
    }
    if not {"pause_type", "exercise_id", "spin_id"} & changes.keys():
        values["pause_type"] = "ESTIRAMIENTO_RAPIDO"
    return values


def create_intervention(user_id, state: str) -> str:
    event_id, intervention_id = uuid.uuid4(), uuid.uuid4()
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion, fin_sesion,
               fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :user, 'com.app', '2026-10-09T14:00:00Z', '2026-10-09T14:30:00Z',
               '2026-10-09T14:30:00Z', 60, 1, 1)""",
        id=event_id,
        user=user_id,
    )
    run(
        """INSERT INTO intervencion (intervencion_id, usuario_id, evento_uso_id, por_limite_diario,
               nivel_solicitado, nivel_aplicado, estado_intervencion)
           VALUES (:id, :user, :event, false, 'SUAVE', 'SUAVE', :state)""",
        id=intervention_id,
        user=user_id,
        event=event_id,
        state=state,
    )
    return str(intervention_id)


def stored_pauses() -> int:
    with engine.connect() as connection:
        return connection.execute(text("SELECT count(*) FROM pausa")).scalar_one()


def code_of(response) -> str:
    return response.json()["error"]["code"]


def test_inicia_una_pausa_manual_por_tipo(client):
    exercise_id = exercise_of_type("Cuello")
    request = body()

    response = client.post(URL, json=request)

    assert response.status_code == 201
    pause = response.json()["data"]
    assert pause["exercise_id"] == str(exercise_id)
    assert pause["local_pause_id"] == request["local_pause_id"]
    assert (pause["origin"], pause["state"]) == ("MANUAL", "STARTED")
    assert pause["intervention_id"] is None
    assert pause["started_at"] == "2026-10-09T15:00:00Z"
    assert pause["effective_configuration"] == {
        "sets": 1, "repetitions": 5, "active_seconds": None,
        "rest_seconds": 0, "estimated_duration_seconds": 20,
    }
    assert pause["estimated_duration_seconds"] == 20
    assert "spin_id" not in pause


def test_un_reintento_devuelve_la_misma_pausa(client):
    exercise_of_type("Cuello")
    request = body()
    first = client.post(URL, json=request)

    retry = client.post(URL, json=request)
    same_local = client.post(URL, json={**request, "operation_id": str(uuid.uuid4())})

    assert (retry.status_code, same_local.status_code) == (200, 200)
    assert retry.json() == first.json() == same_local.json()
    assert stored_pauses() == 1


@pytest.mark.parametrize(
    "changes",
    [{"config_version": 2}, {"local_pause_id": str(uuid.uuid4())}, {"pause_type": "PAUSA_OCULAR"}],
)
def test_reutilizar_los_identificadores_con_otro_contenido_es_conflicto(client, changes):
    exercise_of_type("Cuello")
    request = body()
    client.post(URL, json=request)

    response = client.post(URL, json={**request, **changes})

    assert response.status_code == 409
    assert code_of(response) == "IDEMPOTENCY_CONFLICT"
    assert stored_pauses() == 1


def test_dos_envios_simultaneos_crean_una_sola_pausa(client):
    exercise_of_type("Cuello")
    request = body()

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda _: client.post(URL, json=request), range(4)))

    assert sorted(response.status_code for response in responses) == [200, 200, 200, 201]
    assert stored_pauses() == 1


def test_congela_la_configuracion_al_iniciar(client):
    exercise_id = exercise_of_type("Cuello")
    preference = {"sets": 3, "active_seconds": None, "rest_seconds": 10, "allowed_context_ids": [], "excluded": False}
    url = f"/api/v1/me/exercise-preferences/{exercise_id}"
    client.put(url, json=preference, headers={"If-Match": '"0"'})
    pause_id = client.post(URL, json=body()).json()["data"]["id"]
    client.put(url, json={**preference, "sets": 8}, headers={"If-Match": '"1"'})

    pause = client.get(f"{URL}/{pause_id}").json()["data"]

    assert pause["effective_configuration"]["sets"] == 3
    assert pause["estimated_duration_seconds"] == 80


def test_por_tipo_no_sugiere_excluidos_ni_ejercicios_sin_camara_para_mediapipe(client):
    excluded = exercise_of_type("Excluido", camera=True)
    exercise_of_type("Sin cámara")
    client.put(
        f"/api/v1/me/exercise-preferences/{excluded}",
        json={"sets": 1, "active_seconds": None, "rest_seconds": 0, "allowed_context_ids": [], "excluded": True},
        headers={"If-Match": '"0"'},
    )

    response = client.post(URL, json=body(verification_method="MEDIAPIPE"))

    assert response.status_code == 409
    assert code_of(response) == "NO_COMPATIBLE_EXERCISE"


def test_un_ejercicio_excluido_se_puede_elegir_a_mano(client):
    exercise_id = exercise_of_type("Excluido")
    client.put(
        f"/api/v1/me/exercise-preferences/{exercise_id}",
        json={"sets": 1, "active_seconds": None, "rest_seconds": 0, "allowed_context_ids": [], "excluded": True},
        headers={"If-Match": '"0"'},
    )

    response = client.post(URL, json=body(exercise_id=str(exercise_id)))

    assert response.status_code == 201
    assert response.json()["data"]["pause_type"] == "ESTIRAMIENTO_RAPIDO"


def test_el_contexto_debe_ser_propio_y_compatible(client, user_id):
    exercise_id = exercise_of_type("Cuello")
    compatible = create_context(user_id, "ESTIRAMIENTO")
    incompatible = create_context(user_id, "CAMINATA")
    foreign = create_context(create_user())

    assert client.post(URL, json=body(context_id=str(compatible))).status_code == 201
    assert code_of(client.post(URL, json=body(context_id=str(incompatible)))) == "NO_COMPATIBLE_EXERCISE"
    chosen = body(context_id=str(incompatible), exercise_id=str(exercise_id))
    assert code_of(client.post(URL, json=chosen)) == "NO_COMPATIBLE_EXERCISE"
    assert client.post(URL, json=body(context_id=str(foreign))).status_code == 422


def test_la_intervencion_debe_estar_aceptada_y_ser_propia(client, user_id):
    exercise_of_type("Cuello")
    accepted = create_intervention(user_id, "PAUSE_ACCEPTED")
    pending = create_intervention(user_id, "PENDING")
    foreign = create_intervention(create_user(), "PAUSE_ACCEPTED")

    response = client.post(URL, json=body(intervention_id=accepted))

    assert response.status_code == 201
    assert response.json()["data"]["origin"] == "INTERVENTION"
    for invalid in (pending, foreign):
        assert code_of(client.post(URL, json=body(intervention_id=invalid))) == "INVALID_STATE"


@pytest.mark.parametrize(
    "request_body",
    [
        body(pause_type="ESTIRAMIENTO_RAPIDO", exercise_id=str(uuid.uuid4())),
        {key: value for key, value in body().items() if key != "pause_type"},
        {key: value for key, value in body().items() if key != "context_id"},
        body(spin_id=str(uuid.uuid4())),
        body(pause_type="TIME_PRIZE"),
        body(intervention_id=None),
        body(exercise_id=str(uuid.uuid4())),
        body(config_version=0),
        body(occurred_at="2026-10-09T15:00:00.1234567Z"),
        body(duration=30),
    ],
)
def test_rechaza_las_peticiones_invalidas(client, request_body):
    exercise_of_type("Cuello")

    response = client.post(URL, json=request_body)

    assert response.status_code == 422
    assert code_of(response) == "VALIDATION_ERROR"
    assert stored_pauses() == 0


def test_lista_por_fecha_de_la_mas_reciente_a_la_mas_antigua(client):
    exercise_of_type("Cuello")
    for day in ("05", "10", "20"):
        client.post(URL, json=body(occurred_at=f"2026-10-{day}T12:00:00Z"))
    client.post(URL, json=body(occurred_at="2026-11-01T00:00:00Z"))

    first = client.get(URL, params={**RANGE, "limit": 2}).json()
    cursor = first["pagination"]["next_cursor"]
    second = client.get(URL, params={**RANGE, "limit": 2, "cursor": cursor}).json()

    days = [pause["started_at"][8:10] for pause in first["data"] + second["data"]]
    assert days == ["20", "10", "05"]
    assert second["pagination"] == {"next_cursor": None, "has_more": False}
    assert client.get(URL, params={**RANGE, "state": "COMPLETED"}).json()["data"] == []


@pytest.mark.parametrize(
    "params, status",
    [
        ({"from": RANGE["from"]}, 422),
        ({"from": RANGE["to"], "to": RANGE["from"]}, 422),
        ({**RANGE, "from": "2026-10-01"}, 422),
        ({**RANGE, "from": "2026-10-01T00:00:00.1234567Z"}, 422),
        ({**RANGE, "to": "2026-11-01T00:00:00.1234567Z"}, 422),
        ({**RANGE, "state": "OTRO"}, 422),
        ({**RANGE, "limit": 101}, 422),
        ({**RANGE, "cursor": "no-es-un-cursor"}, 400),
    ],
)
def test_valida_los_filtros_del_historial(client, params, status):
    assert client.get(URL, params=params).status_code == status


def test_las_pausas_ajenas_no_se_ven(client):
    exercise_of_type("Cuello")
    pause_id = client_for(create_user()).post(URL, json=body()).json()["data"]["id"]

    assert client.get(f"{URL}/{pause_id}").status_code == 404
    assert client.get(URL, params=RANGE).json()["data"] == []


def test_exige_autenticacion():
    anonymous = TestClient(app)

    assert anonymous.post(URL, json=body()).status_code == 401
    assert anonymous.get(URL, params=RANGE).status_code == 401
