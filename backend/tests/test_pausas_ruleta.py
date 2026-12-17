import uuid

import pytest
from conftest import client_for, create_exercise, create_intervention, create_rule, create_user, run
from sqlalchemy import text

from app.modules.roulette.application import spin_service
from app.shared.database import engine

OCURRIDA = "2026-10-09T15:00:00Z"
ACTIVIDAD, PREMIO = 6, 0


@pytest.fixture
def sorteos(monkeypatch):
    """Fija el valor sorteado; por defecto sale una actividad de ESTIRAMIENTO_RAPIDO."""
    valores = []
    monkeypatch.setattr(spin_service.secrets, "randbelow", lambda tamano: valores.pop(0) if valores else ACTIVIDAD)
    return valores


def crear_ejercicio(nombre: str, **opciones) -> uuid.UUID:
    ejercicio_id = create_exercise(nombre, **opciones)
    run(
        "INSERT INTO ejercicio_tipo_pausa (ejercicio_id, tipo_pausa) VALUES (:id, 'ESTIRAMIENTO_RAPIDO')",
        id=ejercicio_id,
    )
    return ejercicio_id


def girar(client, intervencion_id) -> dict:
    respuesta = client.post(
        f"/api/v1/interventions/{intervencion_id}/roulette/spins",
        json={"event_id": str(uuid.uuid4()), "occurred_at": OCURRIDA},
    )
    return respuesta.json()["data"]["spin"]


def aceptar(client, giro_id):
    return client.post(
        f"/api/v1/roulette/spins/{giro_id}/accept",
        json={"event_id": str(uuid.uuid4()), "occurred_at": OCURRIDA},
    )


def giro_aceptado(client, user_id, giros: int = 1) -> tuple[uuid.UUID, str]:
    """La intervención y el último giro aceptado después de `giros` giros."""
    intervencion_id = create_intervention(user_id, (create_rule(user_id),))
    for _ in range(giros):
        giro = girar(client, intervencion_id)
    aceptar(client, giro["id"])
    return intervencion_id, giro["id"]


def pedir_pausa(client, intervencion_id, giro_id, **cambios):
    cuerpo = {
        "operation_id": str(uuid.uuid4()),
        "local_pause_id": str(uuid.uuid4()),
        "occurred_at": OCURRIDA,
        "context_id": None,
        "verification_method": "MANUAL",
        "config_version": 1,
        "intervention_id": str(intervencion_id),
        "spin_id": str(giro_id),
        **cambios,
    }
    return client.post("/api/v1/pauses", json=cuerpo)


def codigo(respuesta) -> str:
    return respuesta.json()["error"]["code"]


def pausas_guardadas() -> int:
    with engine.connect() as conexion:
        return conexion.execute(text("SELECT count(*) FROM pausa")).scalar_one()


def test_una_pausa_con_giro_conserva_el_giro_y_la_duracion_base(client, user_id, sorteos):
    ejercicio_id = crear_ejercicio("Cuello")
    intervencion_id, giro_id = giro_aceptado(client, user_id)

    respuesta = pedir_pausa(client, intervencion_id, giro_id)

    assert respuesta.status_code == 201
    pausa = respuesta.json()["data"]
    assert pausa["spin_id"] == giro_id
    assert pausa["origin"] == "INTERVENTION"
    assert pausa["intervention_id"] == str(intervencion_id)
    assert pausa["exercise_id"] == str(ejercicio_id)
    assert pausa["pause_type"] == "ESTIRAMIENTO_RAPIDO"
    assert pausa["estimated_duration_seconds"] == 20


def test_el_tercer_giro_duplica_exactamente_la_duracion(client, user_id, sorteos):
    crear_ejercicio("Cuello")
    intervencion_id, giro_id = giro_aceptado(client, user_id, giros=3)

    pausa = pedir_pausa(client, intervencion_id, giro_id).json()["data"]

    assert pausa["estimated_duration_seconds"] == 40
    assert pausa["effective_configuration"]["estimated_duration_seconds"] == 40
    assert pausa["effective_configuration"]["repetitions"] == 10


def test_el_tercer_giro_de_un_ejercicio_por_tiempo_duplica_los_segundos_activos(client, user_id, sorteos):
    crear_ejercicio("Caminar", repetitions=None, active_seconds=120)
    intervencion_id, giro_id = giro_aceptado(client, user_id, giros=3)

    pausa = pedir_pausa(client, intervencion_id, giro_id).json()["data"]

    assert pausa["effective_configuration"]["active_seconds"] == 240
    assert pausa["estimated_duration_seconds"] == 240


def test_el_tercer_giro_reparte_en_series_si_no_cabe_en_una(client, user_id, sorteos):
    # 200 s activos: duplicarlos en una serie pasa el máximo de 300 s.
    crear_ejercicio("Plancha", repetitions=None, active_seconds=200)
    intervencion_id, giro_id = giro_aceptado(client, user_id, giros=3)

    pausa = pedir_pausa(client, intervencion_id, giro_id).json()["data"]

    configuracion = pausa["effective_configuration"]
    assert pausa["estimated_duration_seconds"] == 400
    assert (configuracion["sets"], configuracion["active_seconds"]) == (2, 200)


def test_el_tercer_giro_conserva_el_descanso_y_ajusta_el_resto(client, user_id, sorteos):
    ejercicio_id = crear_ejercicio("Cuello")
    run("UPDATE ejercicio SET series = 2, segundos_descanso = 10 WHERE ejercicio_id = :id", id=ejercicio_id)
    intervencion_id, giro_id = giro_aceptado(client, user_id, giros=3)

    pausa = pedir_pausa(client, intervencion_id, giro_id).json()["data"]

    # Base: 2 x 20 s + 10 s de descanso = 50 s. Doble: 100 s, y solo cabe con una serie de 25 repeticiones.
    configuracion = pausa["effective_configuration"]
    assert pausa["estimated_duration_seconds"] == 100
    assert configuracion["rest_seconds"] == 10
    assert (configuracion["sets"], configuracion["repetitions"]) == (1, 25)


def test_el_tercer_giro_elige_un_ejercicio_que_admita_el_doble(client, user_id, sorteos):
    imposible = crear_ejercicio("Imposible", repetitions=None, active_seconds=300)
    run("UPDATE ejercicio SET series = 10 WHERE ejercicio_id = :id", id=imposible)
    posible = crear_ejercicio("Posible")
    intervencion_id, giro_id = giro_aceptado(client, user_id, giros=3)

    pausa = pedir_pausa(client, intervencion_id, giro_id).json()["data"]

    assert pausa["exercise_id"] == str(posible)


def test_sin_ejercicio_que_admita_el_doble_no_baja_el_factor(client, user_id, sorteos):
    ejercicio_id = crear_ejercicio("Imposible", repetitions=None, active_seconds=300)
    run("UPDATE ejercicio SET series = 10 WHERE ejercicio_id = :id", id=ejercicio_id)
    intervencion_id, giro_id = giro_aceptado(client, user_id, giros=3)

    respuesta = pedir_pausa(client, intervencion_id, giro_id)

    assert respuesta.status_code == 409
    assert codigo(respuesta) == "NO_COMPATIBLE_EXERCISE"
    assert pausas_guardadas() == 0


def test_el_primer_y_segundo_giro_no_duplican(client, user_id, sorteos):
    crear_ejercicio("Cuello")
    intervencion_id, giro_id = giro_aceptado(client, user_id, giros=2)

    pausa = pedir_pausa(client, intervencion_id, giro_id).json()["data"]

    assert pausa["estimated_duration_seconds"] == 20


def test_el_reintento_devuelve_la_misma_pausa_con_su_giro(client, user_id, sorteos):
    crear_ejercicio("Cuello")
    intervencion_id, giro_id = giro_aceptado(client, user_id, giros=3)
    operacion = str(uuid.uuid4())
    local = str(uuid.uuid4())
    primera = pedir_pausa(client, intervencion_id, giro_id, operation_id=operacion, local_pause_id=local)

    reintento = pedir_pausa(client, intervencion_id, giro_id, operation_id=operacion, local_pause_id=local)

    assert reintento.status_code == 200
    assert reintento.json() == primera.json()
    assert pausas_guardadas() == 1


def test_un_giro_crea_como_maximo_una_pausa(client, user_id, sorteos):
    crear_ejercicio("Cuello")
    intervencion_id, giro_id = giro_aceptado(client, user_id)
    pedir_pausa(client, intervencion_id, giro_id)

    otra = pedir_pausa(client, intervencion_id, giro_id)

    assert otra.status_code == 409
    assert codigo(otra) == "INVALID_STATE"
    assert pausas_guardadas() == 1


def test_un_giro_ajeno_o_inexistente_responde_no_encontrado(client, sorteos):
    ajeno = create_user()
    intervencion_ajena, giro_ajeno = giro_aceptado(client_for(ajeno), ajeno)
    crear_ejercicio("Cuello")

    for giro in (giro_ajeno, uuid.uuid4()):
        respuesta = pedir_pausa(client, intervencion_ajena, giro)
        assert respuesta.status_code == 404
        assert codigo(respuesta) == "RESOURCE_NOT_FOUND"


def test_un_giro_sin_aceptar_o_descartado_no_sirve(client, user_id, sorteos):
    crear_ejercicio("Cuello")
    intervencion_id = create_intervention(user_id, (create_rule(user_id),))
    descartado = girar(client, intervencion_id)["id"]
    sin_aceptar = girar(client, intervencion_id)["id"]
    run("UPDATE intervencion SET estado_intervencion = 'PAUSE_ACCEPTED' WHERE intervencion_id = :id", id=intervencion_id)

    for giro in (descartado, sin_aceptar):
        respuesta = pedir_pausa(client, intervencion_id, giro)
        assert respuesta.status_code == 409
        assert codigo(respuesta) == "INVALID_STATE"
    assert pausas_guardadas() == 0


def test_un_premio_de_tiempo_no_crea_pausas(client, user_id, sorteos):
    crear_ejercicio("Cuello")
    sorteos.append(PREMIO)
    intervencion_id, giro_id = giro_aceptado(client, user_id)
    run("UPDATE intervencion SET estado_intervencion = 'PAUSE_ACCEPTED' WHERE intervencion_id = :id", id=intervencion_id)

    respuesta = pedir_pausa(client, intervencion_id, giro_id)

    assert respuesta.status_code == 409
    assert codigo(respuesta) == "INVALID_STATE"


def test_el_giro_debe_ser_de_la_intervencion_indicada(client, user_id, sorteos):
    crear_ejercicio("Cuello")
    _, giro_id = giro_aceptado(client, user_id)
    otra_intervencion = create_intervention(user_id)
    run("UPDATE intervencion SET estado_intervencion = 'PAUSE_ACCEPTED' WHERE intervencion_id = :id", id=otra_intervencion)

    respuesta = pedir_pausa(client, otra_intervencion, giro_id)

    assert respuesta.status_code == 409
    assert codigo(respuesta) == "INVALID_STATE"


def test_un_giro_exige_indicar_la_intervencion(client, user_id, sorteos):
    _, giro_id = giro_aceptado(client, user_id)
    cuerpo = {
        "operation_id": str(uuid.uuid4()), "local_pause_id": str(uuid.uuid4()), "occurred_at": OCURRIDA,
        "context_id": None, "verification_method": "MANUAL", "config_version": 1, "spin_id": giro_id,
    }

    respuesta = client.post("/api/v1/pauses", json=cuerpo)

    assert respuesta.status_code == 422


def test_la_pausa_con_giro_aparece_con_su_giro_en_el_listado_y_el_detalle(client, user_id, sorteos):
    crear_ejercicio("Cuello")
    intervencion_id, giro_id = giro_aceptado(client, user_id)
    pausa_id = pedir_pausa(client, intervencion_id, giro_id).json()["data"]["id"]

    detalle = client.get(f"/api/v1/pauses/{pausa_id}").json()["data"]
    listado = client.get("/api/v1/pauses", params={"from": "2026-10-01T00:00:00Z", "to": "2026-11-01T00:00:00Z"})

    assert detalle["spin_id"] == giro_id
    assert listado.json()["data"][0]["spin_id"] == giro_id
