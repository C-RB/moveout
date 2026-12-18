import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from conftest import client_for, create_context, create_intervention, create_rule, create_user, run
from test_roulette_accept import ACTIVITY_VALUE, PRIZE_VALUE, accept, draws, new_spin, scalar

RUTA = "/api/v1/usage-events/batch"
INICIO = datetime(2026, 10, 9, 15, tzinfo=UTC)


def evento(inicio=INICIO, segundos=60, **cambios):
    fin = inicio + timedelta(seconds=segundos)
    return {
        "event_id": str(uuid.uuid4()),
        "occurred_at": fin.isoformat().replace("+00:00", "Z"),
        "session_started_at": inicio.isoformat().replace("+00:00", "Z"),
        "session_ended_at": fin.isoformat().replace("+00:00", "Z"),
        "app_package": "com.app.ejemplo",
        "usage_seconds": segundos,
        "openings": 1,
        "config_version": 1,
        **cambios,
    }


def enviar(cliente, *eventos):
    respuesta = cliente.post(RUTA, json={"events": list(eventos)})
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["data"]["results"]


@pytest.mark.parametrize(("cantidad", "estado"), [(0, 422), (1, 200), (100, 200), (101, 422)])
def test_tamano_lote(client, cantidad, estado):
    respuesta = client.post(RUTA, json={"events": [evento() for _ in range(cantidad)]})
    assert respuesta.status_code == estado
    if estado == 200:
        assert len(respuesta.json()["data"]["results"]) == cantidad


def test_json_y_uuid_no_correlacionable_rechazan_el_lote(client):
    respuesta = client.post(RUTA, content='{"events": [', headers={"Content-Type": "application/json"})
    assert (respuesta.status_code, respuesta.json()["error"]["code"]) == (400, "INVALID_JSON")
    valido = evento()
    for lote in [{"events": [valido, {"event_id": "mal"}]}, {"events": [valido], "extra": True}]:
        assert client.post(RUTA, json=lote).status_code == 422
    assert enviar(client, valido)[0]["status"] == "ACCEPTED"


@pytest.mark.parametrize(("campo", "valor"), [
    ("occurred_at", "2026-10-09T15:01:00+00:00"),
    ("app_package", "com..app"),
    ("session_ended_at", "2026-10-09T14:59:00Z"),
    ("usage_seconds", 61),
    ("openings", True),
    ("config_version", 0),
    ("local_intervention_id", None),
    ("desconocido", 1),
])
def test_error_individual_preserva_los_eventos_validos(client, campo, valor):
    invalido, valido = evento(**{campo: valor}), evento()
    resultados = enviar(client, invalido, valido)
    assert [r["event_id"] for r in resultados] == [invalido["event_id"], valido["event_id"]]
    assert resultados[0]["status"] == "REJECTED"
    assert resultados[0]["ack"] is None
    assert resultados[0]["error"] == {"code": "VALIDATION_ERROR", "field": "event" if campo == "desconocido" else campo}
    assert resultados[1]["status"] == "ACCEPTED"


def test_idempotencia_por_usuario_y_primer_payload_del_lote(client):
    primero = evento(INICIO + timedelta(hours=1), openings=100_000, config_version=2**40)
    incompatible = evento(event_id=primero["event_id"])
    guardado, duplicado, rechazo = enviar(client, primero, primero, incompatible)
    assert [r["status"] for r in (guardado, duplicado, rechazo)] == ["ACCEPTED", "DUPLICATE", "REJECTED"]
    assert rechazo["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert guardado["ack"]["received_at"] == duplicado["ack"]["received_at"]
    assert enviar(client, primero)[0] == duplicado
    assert enviar(client_for(create_user()), incompatible)[0]["status"] == "ACCEPTED"


def test_sesion_activa_obligatoria(client, user_id):
    assert TestClient(app).post(RUTA, json={"events": [evento()]}).status_code == 401
    run("UPDATE sesion SET fecha_revocacion = now() WHERE usuario_id = :usuario", usuario=user_id)
    assert client.post(RUTA, json={"events": [evento()]}).status_code == 401


def test_reglas_acumuladas_orden_cronologico_y_reconciliacion(client, user_id):
    reglas = {str(create_rule(user_id)), str(create_rule(user_id, "FREQUENT_USE"))}
    previo = evento(segundos=900)
    actual = evento(INICIO + timedelta(minutes=18), segundos=900, local_intervention_id=str(uuid.uuid4()))
    nuevo, anterior = enviar(client, actual, previo)
    assert anterior["intervention_id"] is None
    assert nuevo["event_id"] == actual["event_id"]
    identificador = nuevo["intervention_id"]
    assert identificador
    detalle = client.get(f"/api/v1/interventions/{identificador}").json()["data"]
    assert set(detalle["matched_rule_ids"]) == reglas
    assert detalle["state"] == "PENDING"
    assert detalle["reward_decisions"] == []
    assert detalle["requested_level"] == detalle["applied_level"]
    assert enviar(client, actual)[0]["intervention_id"] == identificador


def test_reconciliacion_sin_destino_no_se_reevalua_ni_se_reasigna(client, user_id):
    local = str(uuid.uuid4())
    primero = evento(segundos=1900, local_intervention_id=local)
    original = enviar(client, primero)[0]
    assert original["status"] == "ACCEPTED"
    assert original["local_intervention_id"] == local
    assert original["intervention_id"] is None
    create_rule(user_id)
    repetido, conflicto = enviar(client, primero, evento(local_intervention_id=local))
    assert repetido["status"] == "DUPLICATE"
    assert repetido["intervention_id"] is None
    assert conflicto["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_lotes_concurrentes_comparten_un_solo_efecto(user_id):
    create_rule(user_id)
    unico = evento(segundos=1800, local_intervention_id=str(uuid.uuid4()))
    clientes = [client_for(user_id), client_for(user_id)]
    with ThreadPoolExecutor(max_workers=2) as grupo:
        resultados = list(grupo.map(lambda cliente: enviar(cliente, unico)[0], clientes))
    assert {r["status"] for r in resultados} == {"ACCEPTED", "DUPLICATE"}
    assert resultados[0]["intervention_id"] == resultados[1]["intervention_id"]
    assert resultados[0]["intervention_id"]
    assert resultados[0]["ack"]["received_at"] == resultados[1]["ack"]["received_at"]


def configurar_limite(usuario, base=1, reinicio="00:00", apps=("com.app.ejemplo",), maximo=2):
    run(
        """INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio,
                                      max_extensiones_diarias, fecha_actualizacion)
           VALUES (:usuario, :base, :reinicio, :maximo, '2026-10-08T00:00:00Z')""",
        usuario=usuario, base=base, reinicio=reinicio, maximo=maximo,
    )
    for paquete in apps:
        run("INSERT INTO limite_diario_app VALUES (:usuario, :app)", usuario=usuario, app=paquete)


def test_limite_compartido_prorratea_en_frontera_y_excluye_otras_apps(client, user_id):
    configurar_limite(user_id, reinicio="12:00", apps=("com.app.ejemplo", "com.app.otra"))
    fuera = evento(INICIO - timedelta(seconds=90), 90, app_package="com.app.fuera")
    cruza = evento(INICIO - timedelta(seconds=30), 60)
    alcanza = evento(INICIO + timedelta(seconds=30), 30, app_package="com.app.otra")
    resultado, parcial, excluido = enviar(client, alcanza, cruza, fuera)
    assert parcial["intervention_id"] is None
    assert excluido["intervention_id"] is None
    detalle = client.get(f"/api/v1/interventions/{resultado['intervention_id']}").json()["data"]
    assert detalle["daily_limit_triggered"]
    assert detalle["matched_rule_ids"] == []


def test_limite_y_reglas_coincidentes_y_acciones_existentes(client, user_id):
    configurar_limite(user_id)
    regla = create_rule(user_id)
    inicial = evento(segundos=1800)
    intervencion = enviar(client, inicial)[0]["intervention_id"]
    ruta = f"/api/v1/interventions/{intervencion}"
    detalle = client.get(ruta).json()["data"]
    assert detalle["matched_rule_ids"] == [str(regla)]
    assert detalle["daily_limit_triggered"]
    respuesta = client.post(f"{ruta}/events", json={
        "event_id": str(uuid.uuid4()), "occurred_at": inicial["occurred_at"], "action": "POSTPONE",
    })
    assert respuesta.status_code == 200, respuesta.text
    segundo = evento(INICIO + timedelta(minutes=30), 1800, local_intervention_id=str(uuid.uuid4()))
    assert enviar(client, segundo)[0]["intervention_id"] is None
    assert client.get(ruta).json()["data"]["postponements"] == 1
    cancela = client.post(f"{ruta}/events", json={
        "event_id": str(uuid.uuid4()), "occurred_at": segundo["occurred_at"], "action": "CANCEL",
    })
    assert cancela.status_code == 200
    tercero = evento(INICIO + timedelta(hours=1), 60)
    nuevo = enviar(client, tercero)[0]["intervention_id"]
    assert nuevo and nuevo != intervencion
    listado = client.get("/api/v1/interventions", params={
        "from": "2020-01-01T00:00:00Z", "to": "2030-01-01T00:00:00Z",
    })
    assert {i["id"] for i in listado.json()["data"]} == {intervencion, nuevo}
    assert enviar(client, segundo)[0]["intervention_id"] is None


def test_limitacion_vence_en_la_frontera_del_dia(client, user_id):
    create_rule(user_id)
    inicial = evento(segundos=1800)
    intervencion = enviar(client, inicial)[0]["intervention_id"]
    limitar = client.post(f"/api/v1/interventions/{intervencion}/events", json={
        "event_id": str(uuid.uuid4()), "occurred_at": inicial["occurred_at"], "action": "LIMIT_APP",
    })
    assert limitar.status_code == 200
    fin = datetime.fromisoformat(limitar.json()["data"]["intervention"]["limited_until"])
    previo = evento(fin - timedelta(minutes=31), 1800)
    posterior = evento(fin, 1800)
    assert enviar(client, previo, posterior)[0]["intervention_id"] is None
    assert enviar(client, posterior)[0]["intervention_id"]


def test_configuracion_pendiente_y_evento_de_otro_dia(client, user_id):
    configurar_limite(user_id, base=10, reinicio="12:00")
    run(
        """INSERT INTO limite_diario_pendiente VALUES
           (:usuario, 1, '12:00', true, 2, '2026-10-09T15:00:00Z')""", usuario=user_id,
    )
    run("INSERT INTO limite_diario_pendiente_app VALUES (:usuario, 'com.app.ejemplo')", usuario=user_id)
    nuevo = evento(INICIO, 60)
    assert enviar(client, nuevo)[0]["intervention_id"]
    viejo = evento(INICIO - timedelta(days=1, minutes=-5), 60)
    assert enviar(client, viejo)[0]["intervention_id"] is None


def test_version_y_reglas_vigentes_sin_inventar_entrega_o_causas_locales(client, user_id):
    create_rule(user_id, enabled=False)
    create_rule(user_id, app_packages=("com.app.otra",))
    run("INSERT INTO version_configuracion_usuario VALUES (:id, 4)", id=user_id)
    datos = evento(segundos=1800, local_intervention_id=str(uuid.uuid4()))
    resultado = enviar(client, datos)[0]
    assert resultado["intervention_id"] is None
    auditoria = scalar("SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = :id", id=datos["event_id"])
    assert auditoria["revision_observada"] == 4
    assert auditoria["resultado"] == "SIN_DESTINO"
    assert auditoria["reglas_servidor"] == []
    assert scalar("SELECT count(*) FROM evento_entrega") == 0
    assert scalar("SELECT count(*) FROM recompensa") == 0


def test_fallo_despues_de_insertar_revierte_lote_completo(client, user_id):
    from sqlalchemy import event as evento_sql

    from app.shared.database import engine
    create_rule(user_id)
    datos = evento(segundos=1800, local_intervention_id=str(uuid.uuid4()))

    def fallar(conn, cursor, statement, parameters, context, executemany):
        if "INSERT INTO intervencion_regla" in statement:
            raise RuntimeError("fallo de prueba después de insertar evento e intervención")

    evento_sql.listen(engine, "before_cursor_execute", fallar)
    try:
        with TestClient(app, headers=client.headers, raise_server_exceptions=False) as cliente:
            respuesta = cliente.post(RUTA, json={"events": [datos, evento()]})
        assert respuesta.status_code == 500
        assert respuesta.json()["error"]["code"] == "INTERNAL_ERROR"
    finally:
        evento_sql.remove(engine, "before_cursor_execute", fallar)
    assert scalar("SELECT count(*) FROM evento_uso") == 0
    assert scalar("SELECT count(*) FROM intervencion") == 0
    assert enviar(client, datos)[0]["status"] == "ACCEPTED"


@pytest.mark.parametrize(("sorteo", "antes", "dispara"), [
    (PRIZE_VALUE, False, False), (PRIZE_VALUE, True, True), (ACTIVITY_VALUE, False, True),
])
def test_solo_cuenta_concesiones_confirmadas_antes_del_instante(client, user_id, draws, sorteo, antes, dispara):
    configurar_limite(user_id)
    origen = create_intervention(user_id)
    run("""UPDATE evento_uso SET paquete_app = 'com.app.ruleta'
           WHERE evento_uso_id = (SELECT evento_uso_id FROM intervencion WHERE intervencion_id = :id)""", id=origen)
    draws.append(sorteo)
    giro = new_spin(client, origen)
    respuesta = accept(client, giro["id"])
    assert respuesta.status_code == 200, respuesta.text
    decision = respuesta.json()["data"]["reward_decision"]
    assert decision["granted"] == (sorteo == PRIZE_VALUE)
    # Se fijan las fechas de prueba lejos del reinicio para evaluar únicamente el orden causal.
    fecha = INICIO + timedelta(seconds=70 if antes else 30)
    if decision["granted"]:
        run("UPDATE recompensa SET dia_logico = '2026-10-09', fecha_otorgamiento = :fecha", fecha=fecha)
    resultado = enviar(client, evento())[0]
    assert bool(resultado["intervention_id"]) == dispara
    assert scalar("SELECT count(*) FROM recompensa") == int(decision["granted"])


def test_pausa_aceptada_y_entrega_usan_el_id_definitivo(client, user_id, draws):
    create_rule(user_id)
    inicial = evento(segundos=1800, local_intervention_id=str(uuid.uuid4()))
    identificador = enviar(client, inicial)[0]["intervention_id"]
    assert scalar("SELECT count(*) FROM evento_entrega") == 0
    giro = new_spin(client, identificador)
    assert accept(client, giro["id"]).status_code == 200
    assert enviar(client, evento(INICIO + timedelta(minutes=31), 1800))[0]["intervention_id"] is None
    assert client.get(f"/api/v1/interventions/{identificador}").json()["data"]["state"] == "PAUSE_ACCEPTED"
    entrega = client.post(f"/api/v1/interventions/{identificador}/delivery-events", json={
        "event_id": str(uuid.uuid4()), "occurred_at": inicial["occurred_at"], "channel": "NOTIFICATION",
        "outcome": "UNKNOWN", "requested_level": "SUAVE", "applied_level": "SUAVE",
    })
    assert entrega.status_code == 200, entrega.text
    assert enviar(client, inicial)[0]["intervention_id"] == identificador
    assert scalar("SELECT count(*) FROM recompensa") == 0


def test_ventana_movil_prorratea_sesion_en_el_borde_e_ignora_aperturas(client, user_id):
    regla = create_rule(user_id, "FREQUENT_USE")
    run("UPDATE regla SET minutos_uso_maximo = 2, minutos_ventana = 4 WHERE regla_id = :id", id=regla)
    anterior = evento(INICIO, 60, openings=2**40)
    excluido = evento(INICIO + timedelta(seconds=120), 120, app_package="com.app.fuera")
    candidato = evento(INICIO + timedelta(seconds=185), 90)
    alcanza = evento(INICIO + timedelta(seconds=275), 30)
    ultimo, resultado, fuera, primero = enviar(client, alcanza, candidato, excluido, anterior)
    assert primero["intervention_id"] is None
    assert fuera["intervention_id"] is None
    assert resultado["intervention_id"] is None
    assert ultimo["intervention_id"]


def test_tardio_no_usa_eventos_posteriores_ni_modifica_reconciliacion(client, user_id):
    regla = create_rule(user_id, "FREQUENT_USE")
    run("UPDATE regla SET minutos_uso_maximo = 2 WHERE regla_id = :id", id=regla)
    reciente = evento(INICIO + timedelta(minutes=10), 70, local_intervention_id=str(uuid.uuid4()))
    assert enviar(client, reciente)[0]["intervention_id"] is None
    tardio = evento(INICIO, 70)
    assert enviar(client, tardio)[0]["intervention_id"] is None
    assert enviar(client, reciente)[0]["intervention_id"] is None
    posterior = evento(INICIO + timedelta(minutes=12), 30)
    assert enviar(client, posterior)[0]["intervention_id"]


def test_legado_con_causas_persistidas_conserva_mapeo(client, user_id):
    definitiva = create_intervention(user_id)
    evento_id = scalar("SELECT evento_uso_id FROM intervencion WHERE intervencion_id = :id", id=definitiva)
    local = uuid.uuid4()
    run("UPDATE evento_uso SET intervencion_local_id = :local WHERE evento_uso_id = :id", local=local, id=evento_id)
    original = evento(
        event_id=str(evento_id), session_started_at="2026-10-09T14:00:00Z", session_ended_at="2026-10-09T14:30:00Z",
        occurred_at="2026-10-09T14:30:00Z", local_intervention_id=str(local),
    )
    recibo = enviar(client, original)[0]
    assert recibo["status"] == "DUPLICATE"
    assert recibo["intervention_id"] == str(definitiva)
    historial = client.get("/api/v1/usage-events", params={
        "from": "2026-10-09T14:00:00Z", "to": "2026-10-09T15:00:00Z",
    }).json()["data"]
    assert historial[0]["received_at"] == recibo["ack"]["received_at"]


def test_contexto_posterior_no_se_atribuye_al_evento_tardio(client, user_id):
    contexto = create_context(user_id)
    respuesta = client.post("/api/v1/me/active-context/events", json={
        "event_id": str(uuid.uuid4()), "occurred_at": "2026-10-09T15:10:00Z",
        "context_id": str(contexto), "source": "MANUAL",
    })
    assert respuesta.status_code == 200, respuesta.text
    temprano, tardio = evento(), evento(INICIO + timedelta(minutes=20))
    enviar(client, tardio, temprano)
    assert scalar(
        "SELECT reconciliacion ->> 'contexto' FROM evento_uso WHERE evento_uso_id = :id", id=temprano["event_id"],
    ) is None
    assert scalar(
        "SELECT reconciliacion ->> 'contexto' FROM evento_uso WHERE evento_uso_id = :id", id=tardio["event_id"],
    ) == str(contexto)


def test_historia_sobrescrita_conserva_uso_sin_declarar_limite(client, user_id):
    configurar_limite(user_id)
    run("""UPDATE limite_diario SET minutos_base = 2 WHERE usuario_id = :id""", id=user_id)
    datos = evento(segundos=1800, local_intervention_id=str(uuid.uuid4()))
    resultado = enviar(client, datos)[0]
    assert resultado["status"] == "ACCEPTED"
    assert resultado["intervention_id"] is None
    auditoria = scalar("SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = :id", id=datos["event_id"])
    assert auditoria["historia_limite_incierta"]
    assert not auditoria["limite_servidor"]
    assert enviar(client, datos)[0]["intervention_id"] is None


def test_openapi_publica_solicitud_respuestas_y_autenticacion(client):
    metodo = client.get("/openapi.json").json()["paths"][RUTA]["post"]
    esquema = metodo["requestBody"]["content"]["application/json"]["schema"]["properties"]["events"]
    assert (esquema["minItems"], esquema["maxItems"]) == (1, 100)
    assert "local_intervention_id" not in esquema["items"]["required"]
    assert set(metodo["responses"]) == {"200", "400", "401", "409", "422", "500"}
    assert metodo["security"] == [{"HTTPBearer": []}]


@pytest.mark.parametrize("operacion", ["CANCEL", "RULETA"])
def test_ingesta_espera_transicion_concurrente_del_mismo_usuario(client, user_id, draws, operacion):
    from threading import Event

    from sqlalchemy import event as evento_sql

    from app.shared.database import engine

    create_rule(user_id)
    inicial = evento(segundos=1800)
    intervencion = enviar(client, inicial)[0]["intervention_id"]
    posterior = evento(INICIO + timedelta(minutes=31), 1800)
    segundo_cliente = client_for(user_id)
    if operacion == "RULETA":
        draws.append(PRIZE_VALUE)
        giro = new_spin(client, intervencion)

    escritura, esperando, continuar = Event(), Event(), Event()

    def bloquear_transicion(conn, cursor, statement, parameters, context, executemany):
        if "UPDATE intervencion" in statement:
            escritura.set()
            assert continuar.wait(10)
        elif escritura.is_set() and "pg_advisory_xact_lock" in statement:
            esperando.set()

    def resolver():
        if operacion == "RULETA":
            return accept(client, giro["id"])
        return client.post(f"/api/v1/interventions/{intervencion}/events", json={
            "event_id": str(uuid.uuid4()), "occurred_at": inicial["occurred_at"], "action": "CANCEL",
        })

    evento_sql.listen(engine, "before_cursor_execute", bloquear_transicion)
    try:
        with ThreadPoolExecutor(max_workers=2) as grupo:
            cierre = grupo.submit(resolver)
            try:
                assert escritura.wait(10)
                ingesta = grupo.submit(enviar, segundo_cliente, posterior)
                assert esperando.wait(10)
            finally:
                continuar.set()
            respuesta = cierre.result(timeout=10)
            assert respuesta.status_code == 200, respuesta.text
            definitiva = ingesta.result(timeout=10)[0]["intervention_id"]
    finally:
        evento_sql.remove(engine, "before_cursor_execute", bloquear_transicion)
    assert definitiva and definitiva != intervencion
    assert scalar("SELECT count(*) FROM recompensa") == int(operacion == "RULETA")


def test_ingesta_espera_configuracion_bloqueada_y_usa_el_nivel_confirmado(client, user_id):
    from threading import Event

    from sqlalchemy import event as evento_sql, text

    from app.shared.database import engine

    create_rule(user_id)
    run("INSERT INTO configuracion (usuario_id, zona_horaria) VALUES (:id, 'America/Santiago')", id=user_id)
    esperando = Event()

    def detectar_configuracion(conn, cursor, statement, parameters, context, executemany):
        if "FROM configuracion" in statement and "FOR UPDATE" in statement:
            esperando.set()

    evento_sql.listen(engine, "before_cursor_execute", detectar_configuracion)
    try:
        with ThreadPoolExecutor(max_workers=1) as grupo:
            with engine.begin() as conexion:
                conexion.execute(text(
                    "UPDATE configuracion SET nivel_intervencion = 'INSISTENCIA' WHERE usuario_id = :id",
                ), {"id": user_id})
                ingesta = grupo.submit(enviar, client, evento(segundos=1800))
                assert esperando.wait(10)
            resultado = ingesta.result(timeout=10)[0]
    finally:
        evento_sql.remove(engine, "before_cursor_execute", detectar_configuracion)
    detalle = client.get(f"/api/v1/interventions/{resultado['intervention_id']}").json()["data"]
    assert detalle["requested_level"] == "INSISTENCIA"


@pytest.mark.parametrize("origen", ["MANUAL", "LONG_SESSION", "FREQUENT_USE", "DIARIO"])
def test_saldo_confirmado_de_pausa_coincide_con_reglas_state(client, user_id, origen):
    from test_resultados_pausa import crear_ejercicio, iniciar_pausa, resultado

    configurar_limite(user_id, base=60)
    dia = client.get("/api/v1/me/rules-state").json()["data"]["day"]
    inicio = datetime.fromisoformat(dia["starts_at"]) + timedelta(minutes=1)
    intervencion = None
    if origen != "MANUAL":
        reglas = () if origen == "DIARIO" else (
            create_rule(user_id, origen, app_packages=("com.app.origen",)),
        )
        intervencion = create_intervention(user_id, reglas)
        run("""UPDATE evento_uso SET paquete_app = 'com.app.origen'
               WHERE evento_uso_id = (SELECT evento_uso_id FROM intervencion WHERE intervencion_id = :id)""",
            id=intervencion)
        respuesta = client.post(f"/api/v1/interventions/{intervencion}/events", json={
            "event_id": str(uuid.uuid4()), "occurred_at": "2026-10-09T15:00:00Z", "action": "ACCEPT_PAUSE",
        })
        assert respuesta.status_code == 200, respuesta.text

    pausa = iniciar_pausa(client, crear_ejercicio("Ejercicio de prueba"), intervencion,
                          ocurrida=inicio.isoformat().replace("+00:00", "Z"))
    fin_pausa = inicio + timedelta(minutes=1)
    cuerpo = resultado(occurred_at=fin_pausa.isoformat().replace("+00:00", "Z"))
    cierre = client.post(f"/api/v1/pauses/{pausa['id']}/results", json=cuerpo)
    assert cierre.status_code == 200, cierre.text
    if origen == "DIARIO":
        assert cierre.json()["data"]["reward_decision"]["granted"]

    # Conserva también la regresión histórica cuando se corrija la elegibilidad de #38.
    run("""INSERT INTO recompensa (recompensa_id, usuario_id, operacion_id, pausa_id,
                                  dia_logico, minutos, fecha_otorgamiento)
           VALUES (:id, :usuario, :operacion, :pausa, :dia, 5, :fecha)
           ON CONFLICT (pausa_id) DO UPDATE SET fecha_otorgamiento = excluded.fecha_otorgamiento""",
        id=uuid.uuid4(), usuario=user_id, operacion=cuerpo["event_id"], pausa=pausa["id"],
        dia=dia["logical_day"], fecha=fin_pausa)
    estado = client.get("/api/v1/me/rules-state").json()["data"]
    assert (estado["effective_minutes"], estado["extra_minutes"], estado["extension_count"]) == (65, 5, 1)

    primero = evento(fin_pausa, 3600)
    assert enviar(client, primero)[0]["intervention_id"] is None
    segundo = evento(fin_pausa + timedelta(seconds=3600), 299)
    assert enviar(client, segundo)[0]["intervention_id"] is None
    umbral = evento(fin_pausa + timedelta(seconds=3899), 1)
    aceptado = enviar(client, umbral)[0]
    assert aceptado["intervention_id"]
    assert enviar(client, umbral)[0]["intervention_id"] == aceptado["intervention_id"]
    assert scalar("SELECT count(*) FROM recompensa") == 1


@pytest.mark.parametrize("exclusion", ["DIA", "USUARIO", "DAILY_CAP"])
def test_saldo_excluye_concesiones_ajenas_y_decisiones_denegadas(client, user_id, draws, exclusion):
    configurar_limite(user_id, maximo=0 if exclusion == "DAILY_CAP" else 2)
    usuario_giro = create_user() if exclusion == "USUARIO" else user_id
    cliente_giro = client_for(usuario_giro) if exclusion == "USUARIO" else client
    candidato = evento()
    origen = create_intervention(usuario_giro)
    run("""UPDATE evento_uso SET paquete_app = 'com.app.origen'
           WHERE evento_uso_id = (SELECT evento_uso_id FROM intervencion WHERE intervencion_id = :id)""",
        id=origen)
    draws.append(PRIZE_VALUE)
    giro = new_spin(cliente_giro, origen)
    decision = accept(cliente_giro, giro["id"]).json()["data"]["reward_decision"]
    assert decision["reason"] == ("DAILY_CAP" if exclusion == "DAILY_CAP" else "GRANTED")
    if decision["granted"]:
        fecha = "2026-10-08" if exclusion == "DIA" else "2026-10-09"
        run("UPDATE recompensa SET dia_logico = :fecha, fecha_otorgamiento = '2026-10-08T15:00:00Z'",
            fecha=fecha)
    assert enviar(client, candidato)[0]["intervention_id"]


@pytest.mark.parametrize(("cambios", "version_cliente"), [(1, 1), (2, 1), (2, 500)])
def test_editar_pendiente_conserva_limite_efectivo(client, user_id, cambios, version_cliente):
    configurar_limite(user_id)
    ruta = "/api/v1/me/daily-limit"
    for version in range(1, cambios + 1):
        respuesta = client.put(ruta, headers={"If-Match": f'"{version}"'}, json={
            "app_packages": ["com.app.ejemplo"], "base_minutes": 5 + version, "reset_time": "08:00",
            "active_break_extensions_enabled": True, "max_daily_extensions": 2,
        })
        assert respuesta.status_code == 200, respuesta.text
    datos = evento(config_version=version_cliente)
    primero = enviar(client, datos)[0]
    assert primero["intervention_id"]
    auditado = scalar("SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = :id", id=datos["event_id"])
    assert auditado["dia_evaluado"] == "2026-10-09"
    assert not auditado["historia_limite_incierta"]
    assert auditado["revision_observada"] == 1 + cambios
    assert enviar(client, datos)[0]["intervention_id"] == primero["intervention_id"]


@pytest.mark.parametrize("cadena", [False, True])
def test_solapamiento_demostrable_dispara_sin_perder_eventos(client, user_id, cadena):
    configurar_limite(user_id)
    regla_larga = create_rule(user_id)
    regla_frecuente = create_rule(user_id, "FREQUENT_USE")
    run("UPDATE regla SET minutos_maximos = 1 WHERE regla_id = :id", id=regla_larga)
    run("UPDATE regla SET minutos_uso_maximo = 1 WHERE regla_id = :id", id=regla_frecuente)
    intervalos = [(0, 25), (20, 25), (40, 25)] if cadena else [(0, 40), (20, 40)]
    sesiones = [evento(INICIO + timedelta(seconds=inicio), duracion) for inicio, duracion in intervalos]
    ultimo, *previos = enviar(client, *reversed(sesiones))
    assert ultimo["event_id"] == sesiones[-1]["event_id"]
    assert all(r["intervention_id"] is None for r in previos)
    assert ultimo["intervention_id"]
    detalle = client.get(f"/api/v1/interventions/{ultimo['intervention_id']}").json()["data"]
    assert detalle["daily_limit_triggered"]
    assert set(detalle["matched_rule_ids"]) == {str(regla_larga), str(regla_frecuente)}
    assert enviar(client, sesiones[-1])[0]["intervention_id"] == ultimo["intervention_id"]
    identica = sesiones[-1] | {"event_id": str(uuid.uuid4())}
    assert enviar(client, identica)[0]["intervention_id"] is None
    assert scalar("SELECT count(*) FROM evento_uso") == len(sesiones) + 1
    assert scalar("SELECT count(*) FROM intervencion") == 1


@pytest.mark.parametrize("materializar", [False, True])
def test_zona_y_reinicio_pendientes_rigen_desde_su_frontera(client, user_id, materializar):
    configurar_limite(user_id, base=90)
    run("""INSERT INTO configuracion (usuario_id, zona_horaria, fecha_actualizacion)
           VALUES (:usuario, 'America/Santiago', '2026-10-08T00:00:00Z')""", usuario=user_id)
    run("""INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
           VALUES (:usuario, 'UTC', '2026-10-09T15:00:00Z')""", usuario=user_id)
    run("""INSERT INTO limite_diario_pendiente VALUES
           (:usuario, 1, '22:00', true, 2, '2026-10-09T15:00:00Z')""", usuario=user_id)
    run("INSERT INTO limite_diario_pendiente_app VALUES (:usuario, 'com.app.ejemplo')", usuario=user_id)

    previo = evento(INICIO - timedelta(minutes=2))
    primero = enviar(client, previo)[0]
    assert primero["intervention_id"] is None
    antes = scalar("SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = :id", id=previo["event_id"])
    assert antes["dia_evaluado"] == "2026-10-09"
    if materializar:
        assert client.get("/api/v1/me/daily-limit").json()["data"]["base_minutes"] == 1
        assert client.get("/api/v1/me/settings").json()["data"]["time_zone"] == "UTC"

    actual = evento(INICIO, config_version=500)
    assert enviar(client, actual)[0]["intervention_id"]
    vigente = scalar("SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = :id", id=actual["event_id"])
    assert vigente["dia_evaluado"] == "2026-10-08"
    assert not vigente["historia_limite_incierta"]
    assert enviar(client, previo)[0]["intervention_id"] is None
    assert scalar("SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = :id", id=previo["event_id"]) == antes

    if materializar:
        regla = create_rule(user_id)
        tardio = evento(INICIO - timedelta(minutes=40), 1800)
        # Resolver la intervención nueva para observar el disparo de la regla en el evento tardío.
        definitivo = enviar(client, actual)[0]["intervention_id"]
        resuelta = client.post(f"/api/v1/interventions/{definitivo}/events", json={
            "event_id": str(uuid.uuid4()), "occurred_at": actual["occurred_at"], "action": "CANCEL",
        })
        assert resuelta.status_code == 200
        nuevo = enviar(client, tardio)[0]["intervention_id"]
        detalle = client.get(f"/api/v1/interventions/{nuevo}").json()["data"]
        assert detalle["matched_rule_ids"] == [str(regla)]
        assert not detalle["daily_limit_triggered"]
        fecha = scalar("SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = :id", id=tardio["event_id"])
        assert fecha["historia_limite_incierta"]


def test_editar_zona_pendiente_conserva_zona_efectiva(client, user_id):
    configurar_limite(user_id)
    run("""INSERT INTO configuracion (usuario_id, zona_horaria, fecha_actualizacion)
           VALUES (:usuario, 'America/Santiago', '2026-10-08T00:00:00Z')""", usuario=user_id)
    for version, zona in enumerate(("UTC", "Europe/Madrid"), start=1):
        respuesta = client.patch("/api/v1/me/settings", headers={"If-Match": f'"{version}"'}, json={"time_zone": zona})
        assert respuesta.status_code == 200, respuesta.text

    actual = evento()
    assert enviar(client, actual)[0]["intervention_id"]
    auditado = scalar("SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = :id", id=actual["event_id"])
    assert auditado["dia_evaluado"] == "2026-10-09"
    assert not auditado["historia_limite_incierta"]


@pytest.mark.parametrize(("salto", "duracion", "historicos"), [
    (1, 3600, 0), (40, 60, 0), (1, 60 * 60 * 24 * 365, 0), (40, 60, 2000),
])
def test_lote_de_cien_con_solapamientos_y_ventana_historica(client, user_id, salto, duracion, historicos):
    regla = create_rule(user_id, "FREQUENT_USE")
    run("UPDATE regla SET minutos_ventana = 1440 WHERE regla_id = :id", id=regla)
    desde = INICIO - timedelta(seconds=historicos * 20)
    run("""INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion,
                                  fin_sesion, fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           SELECT gen_random_uuid(), :usuario, 'com.app.ejemplo', CAST(:desde AS timestamptz) + i * interval '20 seconds',
                  CAST(:desde AS timestamptz) + i * interval '20 seconds' + interval '30 seconds',
                  CAST(:desde AS timestamptz) + i * interval '20 seconds' + interval '30 seconds', 30, 1, 1
             FROM generate_series(0, :cantidad - 1) i""", usuario=user_id, desde=desde, cantidad=historicos)
    lote = [evento(INICIO + timedelta(seconds=i * salto), duracion) for i in range(100)]
    respuestas = enviar(client, *reversed(lote))
    assert all(r["status"] == "ACCEPTED" for r in respuestas)
    assert [r["event_id"] for r in respuestas] == [e["event_id"] for e in reversed(lote)]
    assert sum(r["intervention_id"] is not None for r in respuestas) == 1
    assert scalar("SELECT count(*) FROM evento_uso") == 100 + historicos


def test_limite_actual_identifica_la_vigencia_sin_depender_de_revision_cliente(client, user_id):
    configurar_limite(user_id)
    dia = client.get("/api/v1/me/rules-state").json()["data"]["day"]
    actual = evento(datetime.fromisoformat(dia["starts_at"]), 60, config_version=500)
    assert enviar(client, actual)[0]["intervention_id"]
    evidencia = scalar("SELECT reconciliacion FROM evento_uso WHERE evento_uso_id = :id", id=actual["event_id"])
    assert evidencia["version_cliente_difiere"]
    assert evidencia["dia_evaluado"]
    assert not evidencia["historia_limite_incierta"]



def test_limite_compartido_suma_apps_distintas_con_intervalos_identicos(client, user_id):
    configurar_limite(user_id, apps=("com.app.ejemplo", "com.app.otra"))
    primera, segunda = evento(segundos=30), evento(segundos=30, app_package="com.app.otra")
    resultados = enviar(client, primera, segunda)
    assert sum(fila["intervention_id"] is not None for fila in resultados) == 1
    assert scalar("SELECT count(*) FROM evento_uso") == 2
