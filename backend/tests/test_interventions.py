import uuid

import pytest
from fastapi.testclient import TestClient

from conftest import app, client_for, create_exercise, create_intervention, create_rule, create_user, run
from test_roulette_accept import PRIZE_VALUE, accept, draws, new_spin, scalar

RUTA = "/api/v1/interventions"
DESDE = "2026-10-09T00:00:00Z"
HASTA = "2026-10-10T00:00:00Z"
RANGO = {"from": DESDE, "to": HASTA}
ESTADOS = (
    "PENDING", "POSTPONED", "PAUSE_ACCEPTED", "PAUSE_COMPLETED",
    "IGNORED", "CANCELLED", "LIMITED", "PRIZE_ACCEPTED",
)


def comprobar_error(respuesta, estado, codigo):
    assert respuesta.status_code == estado
    assert respuesta.json()["error"]["code"] == codigo


@pytest.mark.parametrize("query", [
    {"from": DESDE}, {"to": HASTA}, {"desde": DESDE, "hasta": HASTA},
    {**RANGO, "desde": DESDE}, {**RANGO, "hasta": HASTA}, {**RANGO, "extra": "1"},
    {**RANGO, "from": "2026-10-09"}, {**RANGO, "from": "2026-10-09T00:00:00+00:00"},
    {**RANGO, "from": "123"}, {**RANGO, "to": "mal"}, {**RANGO, "to": DESDE},
    {"from": HASTA, "to": DESDE}, {**RANGO, "state": "APP_LIMITED"},
    {**RANGO, "limit": 0}, {**RANGO, "limit": 101}, {**RANGO, "limit": "1.0"},
    [*RANGO.items(), ("state", "PENDING"), ("state", "IGNORED")],
])
def test_listado_valida_la_query(client, query):
    comprobar_error(client.get(RUTA, params=query), 422, "VALIDATION_ERROR")


@pytest.mark.parametrize("cursor", ["", "invalido", "e30=", "W10="])
def test_listado_rechaza_cursor_invalido(client, cursor):
    comprobar_error(client.get(RUTA, params={**RANGO, "cursor": cursor}), 400, "INVALID_CURSOR")


@pytest.mark.parametrize("ruta", [RUTA, f"{RUTA}/{uuid.UUID(int=1)}"])
def test_consulta_requiere_bearer(ruta):
    with TestClient(app) as anonimo:
        comprobar_error(anonimo.get(ruta), 401, "UNAUTHENTICATED")


def test_detalle_valida_uuid_y_rechaza_query(client, user_id):
    comprobar_error(client.get(f"{RUTA}/invalido"), 422, "VALIDATION_ERROR")
    comprobar_error(client.get(f"{RUTA}/{'1' * 32}"), 422, "VALIDATION_ERROR")
    propia = create_intervention(user_id)
    comprobar_error(client.get(f"{RUTA}/{propia}", params={"limit": 1}), 422, "VALIDATION_ERROR")


def fechar(intervencion, fecha=DESDE, estado="PENDING"):
    run(
        """UPDATE intervencion SET fecha_creacion = :fecha, estado_intervencion = :estado
           WHERE intervencion_id = :id""",
        fecha=fecha, estado=estado, id=intervencion,
    )


def test_listado_pagina_por_fecha_uuid_y_propietario(client, user_id):
    otro = create_user()
    empate = [create_intervention(user_id) for _ in range(3)]
    anterior, posterior, ignorada = [create_intervention(user_id) for _ in range(3)]
    ajena = create_intervention(otro)
    for identificador in [*empate, ajena]:
        fechar(identificador)
    fechar(anterior, "2026-10-08T23:59:59Z")
    fechar(posterior, HASTA)
    fechar(ignorada, "2026-10-09T23:59:59Z", "IGNORED")
    query = {**RANGO, "limit": 1, "state": "PENDING"}
    obtenidas = []
    for hay_mas in (True, True, False):
        respuesta = client.get(RUTA, params=query)
        assert respuesta.status_code == 200
        pagina = respuesta.json()
        obtenidas.extend(dato["id"] for dato in pagina["data"])
        assert pagina["pagination"]["has_more"] is hay_mas
        cursor = pagina["pagination"]["next_cursor"]
        if hay_mas:
            comprobar_error(
                client_for(otro).get(RUTA, params={**query, "cursor": cursor}), 400, "INVALID_CURSOR",
            )
            query["cursor"] = cursor
        else:
            assert cursor is None
    assert obtenidas == sorted(map(str, empate), reverse=True)
    assert [dato["id"] for dato in client.get(RUTA, params=RANGO).json()["data"]] == [
        str(ignorada), *obtenidas,
    ]
    assert client.get(RUTA, params={**RANGO, "state": "CANCELLED"}).json() == {
        "data": [], "pagination": {"has_more": False, "next_cursor": None},
    }
    cabeceras = {"x-request-id": "req_prueba"}
    ajena_resp = client.get(f"{RUTA}/{ajena}", headers=cabeceras)
    ausente_resp = client.get(f"{RUTA}/{uuid.UUID(int=1)}", headers=cabeceras)
    comprobar_error(ajena_resp, 404, "RESOURCE_NOT_FOUND")
    assert ajena_resp.json() == ausente_resp.json()


@pytest.mark.parametrize("estado", ESTADOS)
def test_representacion_persistida_es_identica_en_ambas_consultas(client, user_id, estado):
    reglas = [create_rule(user_id), create_rule(user_id)]
    intervencion = create_intervention(user_id, (*reglas, create_rule(create_user())))
    reanudar = HASTA if estado == "POSTPONED" else None
    limitada = HASTA if estado == "LIMITED" else None
    run(
        """UPDATE intervencion SET estado_intervencion = :estado, fecha_creacion = :creada,
            reanudar_en = :reanudar, limitada_hasta = :limitada, aplazamientos = 2,
            nivel_solicitado = 'LIMITACION', nivel_aplicado = 'INSISTENCIA', por_limite_diario = true
           WHERE intervencion_id = :id""",
        estado=estado, creada="2026-10-08T21:00:00-03:00", reanudar=reanudar,
        limitada=limitada, id=intervencion,
    )
    detalle = client.get(f"{RUTA}/{intervencion}").json()["data"]
    assert detalle == {
        "id": str(intervencion),
        "usage_event_id": str(scalar("SELECT evento_uso_id FROM intervencion WHERE intervencion_id = :id", id=intervencion)),
        "app_package": "com.app.ejemplo", "matched_rule_ids": sorted(map(str, reglas)),
        "daily_limit_triggered": True, "requested_level": "LIMITACION", "applied_level": "INSISTENCIA",
        "state": estado, "postponements": 2, "resume_at": reanudar, "limited_until": limitada,
        "created_at": DESDE, "reward_decisions": [],
    }
    assert client.get(RUTA, params={**RANGO, "state": estado}).json()["data"] == [detalle]


@pytest.mark.parametrize("premio,cupo,motivo", [
    (False, 2, "NOT_ELIGIBLE"), (True, 0, "DAILY_CAP"), (True, 2, "GRANTED"),
])
def test_decision_real_de_ruleta_y_reintento(client, user_id, draws, premio, cupo, motivo):
    if premio:
        draws.append(PRIZE_VALUE)
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base, max_extensiones_diarias) VALUES (:id, 60, :cupo)",
        id=user_id, cupo=cupo,
    )
    intervencion = create_intervention(user_id)
    fechar(intervencion)
    giro = new_spin(client, intervencion)
    evento = uuid.uuid4()
    primera = accept(client, giro["id"], evento)
    assert primera.status_code == 200
    datos = primera.json()["data"]
    assert datos["reward_decision"]["reason"] == motivo
    assert datos["intervention"]["reward_decisions"] == [datos["reward_decision"]]
    assert client.get(f"{RUTA}/{intervencion}").json()["data"] == datos["intervention"]
    assert client.get(RUTA, params=RANGO).json()["data"] == [datos["intervention"]]
    repetida = accept(client, giro["id"], evento).json()["data"]
    assert repetida == {**datos, "ack": {**datos["ack"], "status": "DUPLICATE"}}
    assert scalar("SELECT count(*) FROM decision_recompensa") == 1
    assert scalar("SELECT count(*) FROM recompensa") == int(motivo == "GRANTED")


def crear_pausa(usuario, ejercicio, intervencion=None):
    pausa = uuid.uuid4()
    run(
        """INSERT INTO pausa (pausa_id, usuario_id, pausa_local_id, ejercicio_id, intervencion_id,
               origen, tipo_pausa, metodo_verificacion, estado_pausa, fecha_inicio, series_efectivas,
               repeticiones_efectivas, segundos_descanso_efectivos, duracion_estimada_segundos, version_configuracion)
           VALUES (:id, :usuario, :id, :ejercicio, :intervencion, :origen, 'ESTIRAMIENTO_RAPIDO',
               'MANUAL', 'COMPLETED', :fecha, 1, 5, 0, 20, 1)""",
        id=pausa, usuario=usuario, ejercicio=ejercicio, intervencion=intervencion,
        origen="INTERVENTION" if intervencion else "MANUAL", fecha=DESDE,
    )
    return pausa


def conceder(pausa, usuario, *, minutos=5):
    recompensa = uuid.uuid4()
    run(
        """INSERT INTO recompensa (recompensa_id, usuario_id, operacion_id, pausa_id, dia_logico,
               minutos, fecha_otorgamiento) VALUES (:id, :usuario, :id, :pausa, '2026-10-08', :minutos, :fecha)""",
        id=recompensa, usuario=usuario, pausa=pausa, minutos=minutos, fecha="2026-10-08T21:00:00-03:00",
    )
    return recompensa


def guardar_decision(indice, usuario, intervencion, pausa, motivo, recompensa=None, fecha=DESDE):
    run(
        """INSERT INTO decision_recompensa (decision_recompensa_id, usuario_id, intervencion_id,
               pausa_id, motivo, recompensa_id, fecha_decision)
           VALUES (:id, :usuario, :intervencion, :pausa, :motivo, :recompensa, :fecha)""",
        id=uuid.UUID(int=indice), usuario=usuario, intervencion=intervencion, pausa=pausa,
        motivo=motivo, recompensa=recompensa, fecha=fecha,
    )


def test_decisiones_de_pausa_validan_todo_el_origen_y_no_modifican_datos(client, user_id, draws):
    ajeno = create_user()
    intervencion = create_intervention(user_id, (create_rule(user_id), create_rule(user_id)))
    fechar(intervencion)
    ejercicio = create_exercise("Ejercicio de prueba")
    giro = new_spin(client, intervencion)
    evento = uuid.uuid4()
    aceptacion = accept(client, giro["id"], evento)
    assert aceptacion.status_code == 200
    run("UPDATE decision_recompensa SET fecha_decision = :fecha WHERE giro_ruleta_id = :id",
        fecha=HASTA, id=giro["id"])
    concedida = crear_pausa(user_id, ejercicio, intervencion)
    premio = conceder(concedida, user_id)
    guardar_decision(2, user_id, intervencion, concedida, "GRANTED", premio)
    guardar_decision(1, user_id, intervencion, crear_pausa(user_id, ejercicio, intervencion), "DUPLICATE")
    guardar_decision(3, user_id, intervencion, crear_pausa(user_id, ejercicio, intervencion), "PENDING_DEPENDENCY")
    guardar_decision(4, user_id, None, crear_pausa(user_id, ejercicio), "NOT_ELIGIBLE")
    guardar_decision(5, user_id, intervencion, crear_pausa(user_id, ejercicio), "DAILY_CAP")
    guardar_decision(6, user_id, intervencion, crear_pausa(ajeno, ejercicio), "NOT_ELIGIBLE")
    pausa = crear_pausa(user_id, ejercicio, intervencion)
    guardar_decision(7, user_id, intervencion, pausa, "GRANTED", conceder(pausa, ajeno))
    pausa = crear_pausa(user_id, ejercicio, intervencion)
    guardar_decision(8, user_id, intervencion, pausa, "GRANTED", conceder(crear_pausa(user_id, ejercicio), user_id))
    denegada = crear_pausa(user_id, ejercicio, intervencion)
    guardar_decision(9, user_id, intervencion, denegada, "DAILY_CAP")
    conceder(denegada, user_id)
    origen_incompatible = crear_pausa(user_id, ejercicio, intervencion)
    concedida_incompatible = conceder(origen_incompatible, user_id)
    guardar_decision(10, user_id, intervencion, crear_pausa(user_id, ejercicio, intervencion),
                    "GRANTED", concedida_incompatible)
    historica = crear_pausa(user_id, ejercicio, intervencion)
    premio_historico = conceder(historica, user_id)
    guardar_decision(11, ajeno, create_intervention(ajeno), historica, "NOT_ELIGIBLE")
    incompleta = crear_pausa(user_id, ejercicio, intervencion)
    run("UPDATE pausa SET estado_pausa = 'STARTED' WHERE pausa_id = :id", id=incompleta)
    conceder(incompleta, user_id)
    conceder(crear_pausa(user_id, ejercicio), user_id)
    conceder(crear_pausa(user_id, ejercicio, intervencion), ajeno)
    conceder(crear_pausa(ajeno, ejercicio, create_intervention(ajeno)), user_id)
    conceder(crear_pausa(user_id, ejercicio, intervencion), user_id, minutos=10)

    consulta = """SELECT jsonb_build_array(
        (SELECT jsonb_agg(i ORDER BY intervencion_id) FROM intervencion i),
        (SELECT jsonb_agg(d ORDER BY decision_recompensa_id) FROM decision_recompensa d),
        (SELECT jsonb_agg(r ORDER BY recompensa_id) FROM recompensa r),
        (SELECT jsonb_agg(e ORDER BY evento_uso_id) FROM evento_uso e)
    )"""
    antes = scalar(consulta)
    detalle = client.get(f"{RUTA}/{intervencion}").json()["data"]
    assert client.get(RUTA, params={**RANGO, "limit": 1}).json() == {
        "data": [detalle], "pagination": {"has_more": False, "next_cursor": None},
    }
    assert detalle["reward_decisions"] == [
        {"granted": False, "reason": "DUPLICATE", "reward": None},
        {"granted": True, "reason": "GRANTED", "reward": {
            "id": str(premio), "source": "PAUSA_ACTIVA", "source_id": str(concedida),
            "minutes": 5, "logical_day": "2026-10-08", "granted_at": DESDE,
        }},
        {"granted": False, "reason": "PENDING_DEPENDENCY", "reward": None},
        {"granted": False, "reason": "DAILY_CAP", "reward": None},
        {"granted": False, "reason": "NOT_ELIGIBLE", "reward": None},
    ] + [
        {"granted": True, "reason": "GRANTED", "reward": {
            "id": str(id_premio), "source": "PAUSA_ACTIVA", "source_id": str(id_pausa),
            "minutes": 5, "logical_day": "2026-10-08", "granted_at": DESDE,
        }}
        for id_premio, id_pausa in sorted([
            (premio_historico, historica), (concedida_incompatible, origen_incompatible),
        ])
    ]
    repetida = accept(client, giro["id"], evento).json()["data"]
    assert repetida["ack"]["status"] == "DUPLICATE"
    assert repetida["reward_decision"] == aceptacion.json()["data"]["reward_decision"]
    assert repetida["intervention"] == detalle
    assert scalar(consulta) == antes


@pytest.mark.parametrize("aceptado,descartado,premio_de_tiempo,decision_ajena", [
    pytest.param(True, False, True, False, id="aceptado"),
    pytest.param(True, False, True, True, id="aceptado-con-decision-ajena"),
    pytest.param(False, True, True, False, id="descartado"),
    pytest.param(False, False, True, False, id="nunca-aceptado"),
    pytest.param(True, False, False, False, id="actividad"),
])
def test_recuperacion_de_ruleta_exige_origen_valido(
    client, user_id, draws, aceptado, descartado, premio_de_tiempo, decision_ajena,
):
    ajeno = create_user()
    intervencion = create_intervention(user_id)
    fechar(intervencion)
    giro_ajeno = new_spin(client_for(ajeno), create_intervention(ajeno))
    run(
        """INSERT INTO decision_recompensa (decision_recompensa_id, usuario_id, intervencion_id,
               giro_ruleta_id, motivo) VALUES (:id, :usuario, :intervencion, :giro, 'NOT_ELIGIBLE')""",
        id=uuid.uuid4(), usuario=user_id, intervencion=intervencion, giro=giro_ajeno["id"],
    )
    if premio_de_tiempo:
        draws.append(PRIZE_VALUE)
    giro_propio = new_spin(client, intervencion)
    run("UPDATE giro_ruleta SET aceptado = :aceptado, descartado = :descartado WHERE giro_ruleta_id = :id",
        aceptado=aceptado, descartado=descartado, id=giro_propio["id"])
    if decision_ajena:
        run(
            """INSERT INTO decision_recompensa (decision_recompensa_id, usuario_id, intervencion_id,
                   giro_ruleta_id, motivo) VALUES (:id, :usuario, :intervencion, :giro, 'DAILY_CAP')""",
            id=uuid.uuid4(), usuario=ajeno, intervencion=create_intervention(ajeno), giro=giro_propio["id"],
        )
    if aceptado:
        fechar(intervencion, estado="CANCELLED")
    premio = uuid.uuid4()
    run(
        """INSERT INTO recompensa (recompensa_id, usuario_id, operacion_id, giro_ruleta_id,
               dia_logico, minutos, fecha_otorgamiento)
           VALUES (:id, :usuario, :id, :giro, '2026-10-09', 5, :fecha)""",
        id=premio, usuario=user_id, giro=giro_propio["id"], fecha=DESDE,
    )
    detalle = client.get(f"{RUTA}/{intervencion}").json()["data"]
    esperado = [{"granted": True, "reason": "GRANTED", "reward": {
        "id": str(premio), "source": "RULETA", "source_id": giro_propio["id"],
        "minutes": 5, "logical_day": "2026-10-09", "granted_at": DESDE,
    }}] if aceptado and premio_de_tiempo else []
    assert detalle["reward_decisions"] == esperado
    assert detalle["state"] == ("CANCELLED" if aceptado else "PENDING")
    assert client.get(RUTA, params=RANGO).json()["data"] == [detalle]
    assert scalar("SELECT count(*) FROM recompensa") == 1
    assert scalar("SELECT count(*) FROM decision_recompensa") == 1 + int(decision_ajena)


def test_openapi_documenta_filtros_bearer_y_errores():
    rutas = app.openapi()["paths"]
    lista = rutas[RUTA]["get"]
    detalle = rutas[f"{RUTA}/{{id}}"]["get"]
    assert {parametro["name"]: parametro["required"] for parametro in lista["parameters"]} == {
        "from": True, "to": True, "state": False, "limit": False, "cursor": False,
    }
    assert {parametro["name"] for parametro in detalle["parameters"]} == {"id"}
    assert lista["security"] == detalle["security"] == [{"HTTPBearer": []}]
    assert set(lista["responses"]) == {"200", "400", "401", "422", "500"}
    assert set(detalle["responses"]) == {"200", "401", "404", "422", "500"}


def test_listado_paginado_recupera_solo_los_premios_de_cada_intervencion(client, user_id):
    ejercicio = create_exercise("Ejercicio de prueba")
    anterior, posterior = [create_intervention(user_id) for _ in range(2)]
    fechar(anterior)
    fechar(posterior, "2026-10-09T12:00:00Z")
    premios = {}
    for intervencion in (anterior, posterior):
        premios[intervencion] = sorted(
            str(conceder(crear_pausa(user_id, ejercicio, intervencion), user_id)) for _ in range(2)
        )
    query = {**RANGO, "limit": 1}
    for intervencion, hay_mas in ((posterior, True), (anterior, False)):
        pagina = client.get(RUTA, params=query).json()
        detalle = client.get(f"{RUTA}/{intervencion}").json()["data"]
        assert pagina["data"] == [detalle]
        assert [decision["reward"]["id"] for decision in detalle["reward_decisions"]] == premios[intervencion]
        assert pagina["pagination"]["has_more"] is hay_mas
        cursor = pagina["pagination"]["next_cursor"]
        if hay_mas:
            assert cursor
            query["cursor"] = cursor
        else:
            assert cursor is None


@pytest.mark.parametrize("con_regla,por_limite", [(True, False), (True, True), (False, True), (False, False)])
def test_intervencion_requiere_al_menos_un_disparador_propio(client, user_id, con_regla, por_limite):
    propias = (create_rule(user_id),) if con_regla else ()
    intervencion = create_intervention(user_id, (*propias, create_rule(create_user())))
    fechar(intervencion)
    run("UPDATE intervencion SET por_limite_diario = :limite WHERE intervencion_id = :id",
        limite=por_limite, id=intervencion)
    consulta = """SELECT to_jsonb(i) FROM intervencion i WHERE intervencion_id = :id"""
    antes = scalar(consulta, id=intervencion)
    lista = client.get(RUTA, params=RANGO)
    detalle = client.get(f"{RUTA}/{intervencion}")
    if con_regla or por_limite:
        assert lista.status_code == detalle.status_code == 200
        dato = detalle.json()["data"]
        assert lista.json()["data"] == [dato]
        assert dato["daily_limit_triggered"] is por_limite
        assert dato["matched_rule_ids"] == list(map(str, propias))
    else:
        comprobar_error(lista, 500, "INTERNAL_ERROR")
        comprobar_error(detalle, 500, "INTERNAL_ERROR")
    assert scalar(consulta, id=intervencion) == antes
