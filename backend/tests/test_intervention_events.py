import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

from app.modules.daily_limit.api.dependencies import get_daily_quota
from app.shared.database import engine
from conftest import app, client_for, create_intervention, create_rule, create_user, run
from test_interventions import RANGO, RUTA, comprobar_error, fechar
from test_pauses import body, exercise_of_type
from test_roulette_accept import ACTIVITY_VALUE, PRIZE_VALUE, accept, draws, new_spin, scalar

INSTANTE = "2026-10-09T15:00:00.123456Z"
DESTINOS = {
    "POSTPONE": "POSTPONED", "ACCEPT_PAUSE": "PAUSE_ACCEPTED",
    "CANCEL": "CANCELLED", "IGNORE": "IGNORED", "LIMIT_APP": "LIMITED",
}


def evento(accion="POSTPONE", **campos):
    return {"action": accion, "event_id": str(uuid.uuid4()), "occurred_at": INSTANTE, **campos}


def ruta(intervencion):
    return f"{RUTA}/{intervencion}/events"


def enviar(client, intervencion, datos):
    respuesta = client.post(ruta(intervencion), json=datos)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["data"]


def test_evento_requiere_autenticacion_y_propiedad(client, user_id):
    propia = create_intervention(user_id)
    datos = evento()
    with TestClient(app) as anonimo:
        comprobar_error(anonimo.post(ruta(propia), json=datos), 401, "UNAUTHENTICATED")
    enviar(client, propia, datos)
    for identificador in (uuid.uuid4(), create_intervention(create_user())):
        respuesta = client.post(ruta(identificador), json=datos, headers={"x-request-id": "req_prueba"})
        assert respuesta.status_code == 404
        assert respuesta.json() == {"error": {
            "code": "RESOURCE_NOT_FOUND", "message": "No se puede completar la operación",
            "details": [], "request_id": "req_prueba",
        }}


def test_exige_identificador_definitivo_y_sin_query(client, user_id):
    propia, local = create_intervention(user_id), uuid.uuid4()
    run("""UPDATE evento_uso SET intervencion_local_id = :local WHERE evento_uso_id =
           (SELECT evento_uso_id FROM intervencion WHERE intervencion_id = :id)""", local=local, id=propia)
    datos = evento()
    for url in (ruta("invalido"), ruta(propia.hex), ruta(propia) + "?extra=1"):
        comprobar_error(client.post(url, json=datos), 422, "VALIDATION_ERROR")
    comprobar_error(client.post(ruta(local), json=datos), 404, "RESOURCE_NOT_FOUND")
    assert enviar(client, propia, datos)["intervention"]["id"] == str(propia)


@pytest.mark.parametrize("campos", [
    {"event_id": "abc"}, {"event_id": uuid.uuid4().hex}, {"event_id": 1},
    {"occurred_at": 1}, {"occurred_at": "2026-10-09T10:00:00+00:00"},
    {"occurred_at": "2026-10-09T15:00:00.1234567Z"}, {"occurred_at": "ayer"},
    {"occurred_at": "9999-12-31T23:59:59Z"},
    {"action": "PAUSE_COMPLETED"}, {"applied_level": None}, {"applied_level": "OTRO"},
    {"postponements": 1}, {"requested_level": "SUAVE"},
])
def test_entrada_estricta(client, user_id, campos):
    respuesta = client.post(ruta(create_intervention(user_id)), json={**evento(), **campos})
    comprobar_error(respuesta, 422, "VALIDATION_ERROR")


def test_limit_app_rechaza_guion_bajo_sin_mutar_ni_consumir_event_id(client, user_id):
    propia = create_intervention(user_id)
    instante = datetime.fromisoformat("2026-10-09T15:00:00Z")
    with Session(engine) as sesion:
        cupo_anterior = get_daily_quota(sesion).today(user_id, instante)
    anterior = client.get(f"{RUTA}/{propia}").json()["data"]
    datos = evento(
        "LIMIT_APP", event_id="33333333-3333-4333-8333-333333333333",
        occurred_at="2026-10-09_15:00:00Z",
    )

    comprobar_error(client.post(ruta(propia), json=datos), 422, "VALIDATION_ERROR")
    assert client.get(f"{RUTA}/{propia}").json()["data"] == anterior
    assert scalar("SELECT count(*) FROM evento_intervencion") == 0
    assert scalar("SELECT count(*) FROM operacion_idempotente") == 0
    assert scalar("SELECT count(*) FROM decision_recompensa") == 0
    assert scalar("SELECT count(*) FROM recompensa") == 0
    with Session(engine) as sesion:
        assert get_daily_quota(sesion).today(user_id, instante) == cupo_anterior

    resultado = enviar(client, propia, {**datos, "occurred_at": "2026-10-09T15:00:00Z"})
    assert resultado["ack"]["status"] == "ACCEPTED"
    assert resultado["intervention"]["state"] == "LIMITED"
    assert resultado["intervention"]["limited_until"] == "2026-10-10T03:00:00Z"


@pytest.mark.parametrize("instante", [
    "2026-10-09 15:00:00Z", "2026-10-09X15:00:00Z", "2026-10-09T15:00Z",
    "2026-10-09", "2026-10-09T15:00:00", "2026-02-30T15:00:00Z",
    1791558000, "1791558000", "20261009T150000Z", "2026-10-09T15:00:00,1Z",
    "2026-10-09T15:00:00z", "2026-10-09T15:00:00+00:00", "2026-10-09T12:00:00-03:00",
])
def test_rechaza_instantes_fuera_del_perfil_de_31(client, user_id, instante):
    propia = create_intervention(user_id)
    comprobar_error(client.post(ruta(propia), json=evento(occurred_at=instante)), 422, "VALIDATION_ERROR")


@pytest.mark.parametrize("instante,canonico,reanudar", [
    ("2026-10-09T15:00:00Z", "2026-10-09T15:00:00Z", "2026-10-09T15:05:00Z"),
    ("2026-10-09t15:00:00.1Z", "2026-10-09T15:00:00.100000Z", "2026-10-09T15:05:00.100000Z"),
    ("2026-10-09T15:00:00.1234560Z", INSTANTE, "2026-10-09T15:05:00.123456Z"),
])
def test_instante_valido_conserva_utc_identidad_y_recepcion(client, user_id, instante, canonico, reanudar):
    propia = create_intervention(user_id)
    datos = evento(occurred_at=instante)
    resultado = enviar(client, propia, datos)
    assert resultado["intervention"]["resume_at"] == reanudar
    assert scalar("SELECT fecha_ocurrencia FROM evento_intervencion") == datetime.fromisoformat(canonico)
    assert enviar(client, propia, {**datos, "occurred_at": canonico}) == {
        **resultado, "ack": {**resultado["ack"], "status": "DUPLICATE"},
    }


@pytest.mark.parametrize("accion,estado", DESTINOS.items())
@pytest.mark.parametrize("aplazada", [False, True])
def test_aplica_acciones_y_coincide_con_consultas(client, user_id, accion, estado, aplazada):
    propia = create_intervention(user_id, (create_rule(user_id),) if aplazada else ())
    fechar(propia)
    if aplazada:
        enviar(client, propia, evento(occurred_at="2026-10-09T14:59:00Z"))
    datos = evento(accion, applied_level="INSISTENCIA")
    respuesta = client.post(ruta(propia), json=datos).json()
    assert set(respuesta) == {"data"}
    resultado = respuesta["data"]
    assert set(resultado) == {"ack", "intervention"}
    acuse = resultado["ack"]
    assert acuse == {"status": "ACCEPTED", "event_id": datos["event_id"], "received_at": acuse["received_at"]}
    assert acuse["received_at"].endswith("Z")
    actual = resultado["intervention"]
    assert actual == client.get(f"{RUTA}/{propia}").json()["data"]
    assert [actual] == client.get(RUTA, params=RANGO).json()["data"]
    assert actual["state"] == estado
    assert actual["requested_level"] == "SUAVE"
    assert actual["applied_level"] == "INSISTENCIA"
    assert actual["postponements"] == int(aplazada) + (accion == "POSTPONE")
    assert actual["resume_at"] == ("2026-10-09T15:05:00.123456Z" if accion == "POSTPONE" else None)
    assert actual["limited_until"] == ("2026-10-10T03:00:00Z" if accion == "LIMIT_APP" else None)
    assert actual["reward_decisions"] == []
    assert scalar("SELECT count(*) FROM recompensa") == 0


@pytest.mark.parametrize("estado", [
    "PAUSE_ACCEPTED", "PAUSE_COMPLETED", "PRIZE_ACCEPTED", "LIMITED", "IGNORED", "CANCELLED",
])
def test_rechaza_nuevos_eventos_en_estados_cerrados(client, user_id, estado):
    propia = create_intervention(user_id)
    run("""UPDATE intervencion SET estado_intervencion = :estado,
           limitada_hasta = CASE WHEN :limitada THEN now() END
           WHERE intervencion_id = :id""", estado=estado, limitada=estado == "LIMITED", id=propia)
    for accion in DESTINOS:
        comprobar_error(client.post(ruta(propia), json=evento(accion)), 409, "INVALID_STATE")
    assert scalar("SELECT count(*) FROM operacion_idempotente") == 0


@pytest.mark.parametrize("accion", ["ACCEPT_PAUSE", "LIMIT_APP"])
def test_dos_aplazamientos_restringen_acciones_y_reintento_devuelve_estado_actual(client, user_id, accion):
    propia = create_intervention(user_id)
    primero = evento(applied_level="LIMITACION")
    acuse = enviar(client, propia, primero)["ack"]
    segundo = enviar(client, propia, evento(occurred_at="2026-10-09T15:01:00Z"))["intervention"]
    assert segundo["resume_at"] == "2026-10-09T15:06:00Z"
    assert segundo["postponements"] == 2
    assert segundo["applied_level"] == "LIMITACION"
    tercero = client.post(ruta(propia), json=evento())
    comprobar_error(tercero, 409, "POSTPONE_LIMIT_REACHED")
    assert tercero.json()["error"]["message"] == "No se permiten más aplazamientos"
    for invalida in ("CANCEL", "IGNORE"):
        comprobar_error(client.post(ruta(propia), json=evento(invalida)), 409, "INVALID_STATE")
    final = enviar(client, propia, evento(accion))["intervention"]
    assert final["state"] == DESTINOS[accion]
    assert final["postponements"] == 2
    assert enviar(client, propia, primero) == {"ack": {**acuse, "status": "DUPLICATE"}, "intervention": final}
    assert scalar("SELECT count(*) FROM evento_intervencion") == 3
    assert scalar("SELECT fecha_ocurrencia FROM evento_intervencion WHERE evento_id = :id",
                  id=primero["event_id"]) == datetime.fromisoformat(INSTANTE)


def test_identidad_incluye_destino_instante_accion_y_nivel_por_usuario(client, user_id):
    propia, otra = create_intervention(user_id), create_intervention(user_id)
    datos = evento("IGNORE")
    enviar(client, propia, datos)
    for cambios in ({"action": "CANCEL"}, {"applied_level": "SUAVE"}, {"occurred_at": "2026-10-09T15:00:00Z"}):
        comprobar_error(client.post(ruta(propia), json={**datos, **cambios}), 409, "IDEMPOTENCY_CONFLICT")
    comprobar_error(client.post(ruta(otra), json=datos), 409, "IDEMPOTENCY_CONFLICT")
    usuario = create_user()
    assert enviar(client_for(usuario), create_intervention(usuario), datos)["ack"]["status"] == "ACCEPTED"


def test_aceptar_habilita_la_pausa_sin_crearla_ni_consumir_otro_evento(client, user_id):
    propia = create_intervention(user_id)
    exercise_of_type("Ejercicio de prueba")
    datos = evento("ACCEPT_PAUSE")
    enviar(client, propia, datos)
    assert scalar("SELECT count(*) FROM pausa") == 0
    inicio = body(intervention_id=str(propia), occurred_at="2026-10-09T15:01:00Z")
    respuesta = client.post("/api/v1/pauses", json=inicio)
    assert respuesta.status_code == 201
    assert respuesta.json()["data"]["intervention_id"] == str(propia)
    assert enviar(client, propia, datos)["ack"]["status"] == "DUPLICATE"
    assert scalar("SELECT count(*) FROM pausa") == 1


def test_intervencion_sin_disparador_propio_falla_antes_de_registrar(client, user_id):
    propia = create_intervention(user_id)
    run("UPDATE intervencion SET por_limite_diario = false WHERE intervencion_id = :id", id=propia)
    comprobar_error(client.post(ruta(propia), json=evento()), 500, "INTERNAL_ERROR")
    assert scalar("SELECT count(*) FROM operacion_idempotente") == 0


@pytest.mark.parametrize("instante,fin", [
    ("2025-01-10T09:29:59Z", "2025-01-10T09:30:00Z"),
    ("2025-01-10T09:30:00Z", "2025-01-11T09:30:00Z"),
    ("2025-01-11T09:30:00Z", "2025-01-12T06:00:00Z"),
])
def test_limita_segun_dia_original_y_configuracion_pendiente(client, user_id, instante, fin):
    run("INSERT INTO configuracion (usuario_id, zona_horaria) VALUES (:u, 'America/New_York')", u=user_id)
    run("INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio) VALUES (:u, 60, '04:30')", u=user_id)
    run("""INSERT INTO limite_diario_pendiente VALUES
           (:u, 60, '06:00', true, 1, '2025-01-11T09:30:00Z')""", u=user_id)
    run("INSERT INTO configuracion_pendiente VALUES (:u, 'UTC', '2025-01-11T09:30:00Z')", u=user_id)
    datos = evento("LIMIT_APP", occurred_at=instante)
    assert enviar(client, create_intervention(user_id), datos)["intervention"]["limited_until"] == fin
    assert scalar("SELECT count(*) FROM limite_diario_pendiente") == 1


def en_paralelo(*operaciones):
    barrera = Barrier(len(operaciones), timeout=10)

    def ejecutar(operacion):
        barrera.wait()
        return operacion()

    with ThreadPoolExecutor(max_workers=len(operaciones)) as grupo:
        return list(grupo.map(ejecutar, operaciones))


def test_mismo_evento_concurrente_y_maximo_con_eventos_distintos(user_id):
    propia = create_intervention(user_id)
    datos = evento()

    def repetir():
        return enviar(client_for(user_id), propia, datos)

    resultados = en_paralelo(repetir, repetir)
    assert sorted(r["ack"]["status"] for r in resultados) == ["ACCEPTED", "DUPLICATE"]
    assert len({r["ack"]["received_at"] for r in resultados}) == 1
    assert all(r["intervention"]["postponements"] == 1 for r in resultados)

    def aplazar():
        return client_for(user_id).post(ruta(propia), json=evento())

    respuestas = en_paralelo(aplazar, aplazar)
    assert sorted(r.status_code for r in respuestas) == [200, 409]
    assert next(r for r in respuestas if r.status_code == 409).json()["error"]["code"] == "POSTPONE_LIMIT_REACHED"
    assert scalar("SELECT aplazamientos FROM intervencion") == 2
    assert scalar("SELECT count(*) FROM evento_intervencion") == 2


@pytest.mark.parametrize("ruleta", [False, True])
def test_solo_una_accion_incompatible_gana_incluso_con_aceptacion_de_giro(client, user_id, draws, ruleta):
    propia = create_intervention(user_id)
    giro = new_spin(client, propia) if ruleta else None

    def aceptar():
        otro = client_for(user_id)
        return accept(otro, giro["id"]) if giro else otro.post(ruta(propia), json=evento("ACCEPT_PAUSE"))

    cancelar, aceptar_pausa = en_paralelo(lambda: client.post(ruta(propia), json=evento("CANCEL")), aceptar)
    assert sorted([cancelar.status_code, aceptar_pausa.status_code]) == [200, 409]
    gana_cancelacion = cancelar.status_code == 200
    comprobar_error(aceptar_pausa if gana_cancelacion else cancelar, 409, "INVALID_STATE")
    assert scalar("SELECT estado_intervencion FROM intervencion") == ("CANCELLED" if gana_cancelacion else "PAUSE_ACCEPTED")
    assert scalar("SELECT count(*) FROM decision_recompensa") == int(ruleta and not gana_cancelacion)


def test_preserva_decision_sin_cupo_y_comparte_identificadores_con_ruleta(client, user_id, draws):
    propia = create_intervention(user_id)
    run("INSERT INTO limite_diario (usuario_id, minutos_base) VALUES (:u, 60)", u=user_id)
    draws.append(PRIZE_VALUE)
    giro = new_spin(client, propia)
    identificador = uuid.uuid4()
    resultado = accept(client, giro["id"], identificador).json()["data"]
    assert resultado["reward_decision"]["reason"] == "DAILY_CAP"
    datos = evento("ACCEPT_PAUSE", event_id=str(identificador))
    comprobar_error(client.post(ruta(propia), json=datos), 409, "IDEMPOTENCY_CONFLICT")
    aceptada = enviar(client, propia, evento("ACCEPT_PAUSE"))
    assert aceptada["intervention"]["reward_decisions"] == [resultado["reward_decision"]]
    assert scalar("SELECT count(*) FROM recompensa") == 0


@pytest.mark.parametrize("sorteo,cupo,estado,motivo,minutos", [
    (ACTIVITY_VALUE, 2, "PAUSE_ACCEPTED", "NOT_ELIGIBLE", 0),
    (PRIZE_VALUE, 2, "PRIZE_ACCEPTED", "GRANTED", 5),
    (PRIZE_VALUE, 0, "POSTPONED", "DAILY_CAP", 0),
])
def test_ruleta_respeta_la_reanudacion_tras_dos_aplazamientos(
    client, user_id, draws, sorteo, cupo, estado, motivo, minutos,
):
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base, max_extensiones_diarias) VALUES (:u, 60, :cupo)",
        u=user_id, cupo=cupo,
    )
    propia = create_intervention(user_id)
    fechar(propia)
    enviar(client, propia, evento())
    aplazada = enviar(client, propia, evento(occurred_at="2026-10-09T15:05:00Z"))["intervention"]
    assert (aplazada["state"], aplazada["postponements"], aplazada["resume_at"]) == (
        "POSTPONED", 2, "2026-10-09T15:10:00Z",
    )

    draws.append(sorteo)
    giro = new_spin(client, propia)
    assert client.get(f"{RUTA}/{propia}").json()["data"] == aplazada
    identificador = uuid.uuid4()
    respuesta = accept(client, giro["id"], identificador)
    assert respuesta.status_code == 200
    datos = respuesta.json()["data"]
    decision = datos["reward_decision"]
    assert decision["reason"] == motivo
    assert decision["granted"] == bool(minutos)
    assert (decision["reward"]["minutes"] if decision["reward"] else 0) == minutos
    reanudar = aplazada["resume_at"] if estado == "POSTPONED" else None
    actual = datos["intervention"]
    assert actual == {
        **aplazada, "state": estado, "resume_at": reanudar, "reward_decisions": [decision],
    }
    persistida = scalar("SELECT reanudar_en FROM intervencion WHERE intervencion_id = :id", id=propia)
    assert persistida == (datetime.fromisoformat(reanudar) if reanudar else None)
    assert client.get(f"{RUTA}/{propia}").json()["data"] == actual
    assert client.get(RUTA, params=RANGO).json()["data"] == [actual]

    reintento = accept(client, giro["id"], identificador)
    assert reintento.status_code == 200
    assert reintento.json()["data"] == {**datos, "ack": {**datos["ack"], "status": "DUPLICATE"}}
    assert scalar("SELECT count(*) FROM evento_intervencion WHERE intervencion_id = :id", id=propia) == 2
    assert scalar("SELECT count(*) FROM recompensa") == int(bool(minutos))
    saldo = client.get("/api/v1/me/rules-state").json()["data"]
    assert (saldo["effective_minutes"], saldo["extension_count"]) == (60 + minutos, int(bool(minutos)))


def test_reintento_tras_premio_muestra_decision_y_conserva_recepcion(client, user_id, draws):
    propia = create_intervention(user_id)
    datos = evento()
    acuse = enviar(client, propia, datos)["ack"]
    draws.append(PRIZE_VALUE)
    giro = new_spin(client, propia)
    premiada = accept(client, giro["id"]).json()["data"]["intervention"]
    assert premiada["state"] == "PRIZE_ACCEPTED"
    assert enviar(client, propia, datos) == {
        "ack": {**acuse, "status": "DUPLICATE"}, "intervention": premiada,
    }
    comprobar_error(client.post(ruta(propia), json=evento("LIMIT_APP")), 409, "INVALID_STATE")
    assert scalar("SELECT count(*) FROM recompensa") == 1


def test_fallo_al_guardar_revierte_evento_acuse_e_intervencion(client, user_id):
    propia = create_intervention(user_id)
    datos = evento()

    def fallar(sesion):
        sesion.flush()
        raise RuntimeError("Fallo de prueba antes del commit")

    event.listen(Session, "before_commit", fallar, once=True)
    try:
        with TestClient(app, headers=client.headers, raise_server_exceptions=False) as fallos:
            comprobar_error(fallos.post(ruta(propia), json=datos), 500, "INTERNAL_ERROR")
    finally:
        event.remove(Session, "before_commit", fallar)
    assert scalar("SELECT count(*) FROM evento_intervencion") == 0
    assert scalar("SELECT count(*) FROM operacion_idempotente") == 0
    assert scalar("SELECT aplazamientos FROM intervencion") == 0
    assert enviar(client, propia, datos)["ack"]["status"] == "ACCEPTED"


def test_openapi_de_eventos():
    esquema = app.openapi()
    operacion = esquema["paths"][f"{RUTA}/{{id}}/events"]["post"]
    assert operacion["security"] == [{"HTTPBearer": []}]
    assert set(operacion["responses"]) == {"200", "401", "404", "409", "422", "500"}
    referencia = operacion["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    entrada = esquema["components"]["schemas"][referencia.split("/")[-1]]
    assert entrada["additionalProperties"] is False
    assert set(entrada["required"]) == {"event_id", "occurred_at", "action"}
    assert set(entrada["properties"]["action"]["enum"]) == set(DESTINOS)
    assert set(entrada["properties"]["applied_level"]["enum"]) == {"SUAVE", "INSISTENCIA", "LIMITACION"}
    modelos = esquema["components"]["schemas"]
    salida = operacion["responses"]["200"]["content"]["application/json"]["schema"]
    envoltorio = modelos[salida["$ref"].split("/")[-1]]
    datos = modelos[envoltorio["properties"]["data"]["$ref"].split("/")[-1]]
    assert datos["properties"]["intervention"]["$ref"] == "#/components/schemas/InterventionOut"
    assert datos["properties"]["ack"]["$ref"] == "#/components/schemas/AckOut"
