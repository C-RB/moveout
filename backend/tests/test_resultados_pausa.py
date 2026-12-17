import uuid
from concurrent.futures import ThreadPoolExecutor

from conftest import client_for, create_intervention, create_user, run
from conftest import create_exercise as crear_ejercicio_sin_tipo
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.shared.database import engine

INICIO = "2026-10-09T15:00:00Z"
FIN = "2026-10-09T15:01:00Z"


def crear_ejercicio(nombre: str, **opciones) -> uuid.UUID:
    ejercicio_id = crear_ejercicio_sin_tipo(nombre, **opciones)
    run(
        "INSERT INTO ejercicio_tipo_pausa (ejercicio_id, tipo_pausa) VALUES (:id, 'ESTIRAMIENTO_RAPIDO')",
        id=ejercicio_id,
    )
    return ejercicio_id


def iniciar_pausa(client, ejercicio_id, intervencion_id=None, ocurrida=INICIO) -> dict:
    cuerpo = {
        "operation_id": str(uuid.uuid4()),
        "local_pause_id": str(uuid.uuid4()),
        "occurred_at": ocurrida,
        "context_id": None,
        "verification_method": "MANUAL",
        "config_version": 1,
        "exercise_id": str(ejercicio_id),
    }
    if intervencion_id:
        cuerpo["intervention_id"] = str(intervencion_id)
    return client.post("/api/v1/pauses", json=cuerpo).json()["data"]


def resultado(**cambios) -> dict:
    cuerpo = {
        "event_id": str(uuid.uuid4()),
        "occurred_at": FIN,
        "method": "MANUAL",
        "outcome": "COMPLETED",
        "repetitions_counted": 5,
        "sets_completed": 1,
        "active_seconds": 20,
        "activity_fulfilled": True,
    }
    return {**cuerpo, **cambios}


def enviar(client, pausa_id, cuerpo):
    return client.post(f"/api/v1/pauses/{pausa_id}/results", json=cuerpo)


def pausa_lista(client, ejercicio_id=None, **opciones) -> str:
    ejercicio_id = ejercicio_id or crear_ejercicio("Cuello")
    return iniciar_pausa(client, ejercicio_id, **opciones)["id"]


def contar(consulta: str, **valores) -> int:
    with engine.connect() as conexion:
        return conexion.execute(text(consulta), valores).scalar_one()


def limitar_extensiones(usuario_id, maximo: int, habilitadas: bool = True):
    run(
        """INSERT INTO limite_diario (usuario_id, minutos_base, max_extensiones_diarias, extensiones_habilitadas)
           VALUES (:usuario, 60, :maximo, :habilitadas)""",
        usuario=usuario_id, maximo=maximo, habilitadas=habilitadas,
    )


def test_completar_la_pausa_concede_cinco_minutos_con_el_formato_del_contrato(client):
    pausa_id = pausa_lista(client)
    cuerpo = resultado()

    respuesta = enviar(client, pausa_id, cuerpo)

    assert respuesta.status_code == 200
    datos = respuesta.json()["data"]
    assert datos["ack"]["status"] == "ACCEPTED"
    assert datos["ack"]["event_id"] == cuerpo["event_id"]
    assert datos["pause"]["id"] == pausa_id
    assert datos["pause"]["state"] == "COMPLETED"
    decision = datos["reward_decision"]
    assert decision["granted"] is True and decision["reason"] == "GRANTED"
    assert decision["reward"]["minutes"] == 5
    assert decision["reward"]["source"] == "PAUSA_ACTIVA"
    assert decision["reward"]["source_id"] == pausa_id
    assert decision["reward"]["logical_day"] == "2026-10-09"
    assert set(datos["adaptation"]) == {"observations", "compliance_rate", "decision", "reason"}


def test_el_reintento_devuelve_la_misma_decision_sin_otro_premio(client):
    pausa_id = pausa_lista(client)
    cuerpo = resultado()
    primera = enviar(client, pausa_id, cuerpo).json()["data"]

    reintento = enviar(client, pausa_id, cuerpo)

    assert reintento.status_code == 200
    datos = reintento.json()["data"]
    assert datos["ack"]["status"] == "DUPLICATE"
    assert datos["ack"]["received_at"] == primera["ack"]["received_at"]
    assert datos["reward_decision"] == primera["reward_decision"]
    assert contar("SELECT count(*) FROM recompensa") == 1
    assert contar("SELECT count(*) FROM resultado_pausa") == 1


def test_el_mismo_event_id_con_otro_contenido_es_conflicto(client):
    pausa_id = pausa_lista(client)
    cuerpo = resultado()
    enviar(client, pausa_id, cuerpo)

    respuesta = enviar(client, pausa_id, {**cuerpo, "active_seconds": 21})

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_el_event_id_de_otra_persona_es_conflicto_sin_revelar_su_resultado(client):
    ajeno = client_for(create_user())
    cuerpo = resultado()
    enviar(ajeno, pausa_lista(ajeno), cuerpo)

    respuesta = enviar(client, pausa_lista(client), cuerpo)

    assert respuesta.status_code == 409
    assert respuesta.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert contar("SELECT count(*) FROM resultado_pausa") == 1


def test_una_pausa_ajena_o_inexistente_responde_no_encontrada(client):
    ajeno = client_for(create_user())
    pausa_ajena = pausa_lista(ajeno)

    for pausa_id in (pausa_ajena, uuid.uuid4()):
        respuesta = enviar(client, pausa_id, resultado())
        assert respuesta.status_code == 404
        assert respuesta.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert contar("SELECT count(*) FROM resultado_pausa") == 0


def test_un_fallo_de_deteccion_no_completa_la_pausa_y_se_puede_reintentar(client):
    pausa_id = pausa_lista(client)

    fallo = enviar(
        client, pausa_id, resultado(outcome="NO_DETECTION", repetitions_counted=0, sets_completed=0,
                                    active_seconds=0, activity_fulfilled=False),
    ).json()["data"]
    cumplida = enviar(client, pausa_id, resultado()).json()["data"]

    assert fallo["pause"]["state"] == "STARTED"
    assert fallo["reward_decision"] == {"granted": False, "reason": "NOT_ELIGIBLE", "reward": None}
    assert cumplida["pause"]["state"] == "COMPLETED"
    assert cumplida["reward_decision"]["granted"] is True


def test_abandonar_cierra_la_pausa_sin_premio_y_no_admite_otro_resultado(client):
    pausa_id = pausa_lista(client)

    abandono = enviar(client, pausa_id, resultado(outcome="ABANDONED", activity_fulfilled=False)).json()["data"]
    despues = enviar(client, pausa_id, resultado())

    assert abandono["pause"]["state"] == "ABANDONED"
    assert abandono["reward_decision"]["granted"] is False
    assert despues.status_code == 409
    assert despues.json()["error"]["code"] == "INVALID_STATE"
    assert contar("SELECT count(*) FROM recompensa") == 0


def test_rechaza_resultados_incoherentes_con_la_pausa(client):
    pausa_id = pausa_lista(client)
    incoherentes = [
        resultado(activity_fulfilled=False),
        resultado(outcome="NO_DETECTION", activity_fulfilled=True),
        resultado(outcome="TECHNICAL_ERROR", activity_fulfilled=True),
        resultado(repetitions_counted=4),
        resultado(sets_completed=0),
        resultado(sets_completed=2),
        resultado(occurred_at="2026-10-09T14:59:00Z"),
        resultado(repetitions_counted=-1),
        resultado(active_seconds=40000),
        resultado(method="CAMARA"),
        resultado(outcome="OTRO"),
        resultado(occurred_at="2026-10-09T15:01:00-03:00"),
        {**resultado(), "video": "no"},
    ]

    for cuerpo in incoherentes:
        respuesta = enviar(client, pausa_id, cuerpo)
        assert respuesta.status_code == 422, cuerpo
        assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"
    assert contar("SELECT count(*) FROM resultado_pausa") == 0


def test_una_pausa_por_tiempo_exige_los_segundos_activos(client):
    ejercicio_id = crear_ejercicio("Plancha", repetitions=None, active_seconds=30)
    pausa_id = pausa_lista(client, ejercicio_id)

    corta = enviar(client, pausa_id, resultado(repetitions_counted=0, active_seconds=29))
    completa = enviar(client, pausa_id, resultado(repetitions_counted=0, active_seconds=30))

    assert corta.status_code == 422
    assert completa.json()["data"]["pause"]["state"] == "COMPLETED"


def test_sin_cupo_la_decision_es_tope_diario_y_el_reintento_la_repite(client, user_id):
    limitar_extensiones(user_id, 1)
    ejercicio_id = crear_ejercicio("Cuello")
    primera = enviar(client, pausa_lista(client, ejercicio_id), resultado()).json()["data"]
    cuerpo = resultado()
    segunda_id = pausa_lista(client, ejercicio_id)

    sin_cupo = enviar(client, segunda_id, cuerpo).json()["data"]
    reintento = enviar(client, segunda_id, cuerpo).json()["data"]

    assert primera["reward_decision"]["reason"] == "GRANTED"
    assert sin_cupo["reward_decision"] == {"granted": False, "reason": "DAILY_CAP", "reward": None}
    assert sin_cupo["pause"]["state"] == "COMPLETED"
    assert reintento["reward_decision"]["reason"] == "DAILY_CAP"
    assert contar("SELECT count(*) FROM recompensa") == 1


def test_con_las_extensiones_desactivadas_la_pausa_no_es_elegible(client, user_id):
    limitar_extensiones(user_id, 3, habilitadas=False)

    datos = enviar(client, pausa_lista(client), resultado()).json()["data"]

    assert datos["pause"]["state"] == "COMPLETED"
    assert datos["reward_decision"]["reason"] == "NOT_ELIGIBLE"
    assert contar("SELECT count(*) FROM recompensa") == 0


def test_un_resultado_tardio_se_atribuye_al_dia_logico_original(client):
    pausa_id = pausa_lista(client, ocurrida="2026-10-10T02:40:00Z")

    datos = enviar(client, pausa_id, resultado(occurred_at="2026-10-10T02:50:00Z")).json()["data"]

    # 23:50 en Chile: todavía es el 9, aunque en UTC ya sea el 10.
    assert datos["reward_decision"]["reward"]["logical_day"] == "2026-10-09"


def test_el_cupo_de_un_dia_no_se_gasta_con_pausas_de_otro_dia(client, user_id):
    limitar_extensiones(user_id, 1)
    ejercicio_id = crear_ejercicio("Cuello")
    ayer = pausa_lista(client, ejercicio_id, ocurrida="2026-10-08T15:00:00Z")
    hoy = pausa_lista(client, ejercicio_id)

    del_dia_anterior = enviar(client, ayer, resultado(occurred_at="2026-10-08T15:01:00Z")).json()["data"]
    del_dia = enviar(client, hoy, resultado()).json()["data"]

    assert del_dia_anterior["reward_decision"]["reward"]["logical_day"] == "2026-10-08"
    assert del_dia["reward_decision"]["reward"]["logical_day"] == "2026-10-09"


def test_dos_pausas_simultaneas_con_un_solo_cupo_conceden_un_solo_premio(client, user_id):
    limitar_extensiones(user_id, 1)
    ejercicio_id = crear_ejercicio("Cuello")
    pausas = [pausa_lista(client, ejercicio_id) for _ in range(2)]

    with ThreadPoolExecutor(max_workers=2) as pool:
        respuestas = list(pool.map(lambda pausa_id: enviar(client, pausa_id, resultado()), pausas))

    motivos = sorted(r.json()["data"]["reward_decision"]["reason"] for r in respuestas)
    assert motivos == ["DAILY_CAP", "GRANTED"]
    assert contar("SELECT count(*) FROM recompensa") == 1


def test_el_mismo_resultado_enviado_a_la_vez_concede_un_solo_premio(client):
    pausa_id = pausa_lista(client)
    cuerpo = resultado()

    with ThreadPoolExecutor(max_workers=6) as pool:
        respuestas = list(pool.map(lambda _: enviar(client, pausa_id, cuerpo), range(6)))

    estados = sorted(r.json()["data"]["ack"]["status"] for r in respuestas)
    assert estados == ["ACCEPTED"] + ["DUPLICATE"] * 5
    assert contar("SELECT count(*) FROM recompensa") == 1


def test_completar_una_pausa_de_intervencion_cierra_la_intervencion(client, user_id):
    intervencion_id = create_intervention(user_id)
    run("UPDATE intervencion SET estado_intervencion = 'PAUSE_ACCEPTED' WHERE intervencion_id = :id", id=intervencion_id)
    pausa_id = pausa_lista(client, intervencion_id=intervencion_id)

    enviar(client, pausa_id, resultado())

    assert contar("SELECT count(*) FROM intervencion WHERE estado_intervencion = 'PAUSE_COMPLETED'") == 1
    assert contar("SELECT count(*) FROM decision_recompensa WHERE intervencion_id = :id", id=intervencion_id) == 1


def completar_pausas(client, ejercicio_id, cumplidas: int, no_cumplidas: int) -> dict:
    ultimo = {}
    for cumplida in [True] * cumplidas + [False] * no_cumplidas:
        pausa_id = pausa_lista(client, ejercicio_id)
        cuerpo = resultado() if cumplida else resultado(outcome="ABANDONED", activity_fulfilled=False)
        ultimo = enviar(client, pausa_id, cuerpo).json()["data"]["adaptation"]
    return ultimo


def test_cinco_pausas_cumplidas_suben_la_dificultad(client, user_id):
    limitar_extensiones(user_id, 10)

    adaptacion = completar_pausas(client, crear_ejercicio("Cuello"), cumplidas=5, no_cumplidas=0)

    assert adaptacion == {"observations": 5, "compliance_rate": 1.0, "decision": "INCREASE",
                          "reason": "Cumplimiento suficiente"}


def test_cuatro_de_cinco_cumplidas_ya_suben_en_el_umbral(client, user_id):
    limitar_extensiones(user_id, 10)

    adaptacion = completar_pausas(client, crear_ejercicio("Cuello"), cumplidas=4, no_cumplidas=1)

    assert adaptacion["compliance_rate"] == 0.8 and adaptacion["decision"] == "INCREASE"


def test_menos_de_la_mitad_cumplidas_bajan_la_dificultad(client, user_id):
    limitar_extensiones(user_id, 10)

    adaptacion = completar_pausas(client, crear_ejercicio("Cuello"), cumplidas=2, no_cumplidas=3)

    assert adaptacion["compliance_rate"] == 0.4 and adaptacion["decision"] == "DECREASE"


def test_entre_el_cincuenta_y_el_ochenta_por_ciento_mantiene(client, user_id):
    limitar_extensiones(user_id, 10)

    adaptacion = completar_pausas(client, crear_ejercicio("Cuello"), cumplidas=3, no_cumplidas=2)

    assert adaptacion["compliance_rate"] == 0.6 and adaptacion["decision"] == "MAINTAIN"


def test_con_menos_de_cinco_pausas_mantiene(client, user_id):
    limitar_extensiones(user_id, 10)

    adaptacion = completar_pausas(client, crear_ejercicio("Cuello"), cumplidas=2, no_cumplidas=0)

    assert adaptacion["observations"] == 2 and adaptacion["decision"] == "MAINTAIN"


def test_solo_cuentan_las_ultimas_cinco_pausas_del_ejercicio(client, user_id):
    limitar_extensiones(user_id, 10)
    ejercicio_id = crear_ejercicio("Cuello")
    completar_pausas(client, ejercicio_id, cumplidas=0, no_cumplidas=3)

    adaptacion = completar_pausas(client, ejercicio_id, cumplidas=5, no_cumplidas=0)

    assert adaptacion["observations"] == 5 and adaptacion["decision"] == "INCREASE"


def test_otro_ejercicio_no_entra_en_la_adaptacion(client, user_id):
    limitar_extensiones(user_id, 10)
    completar_pausas(client, crear_ejercicio("Cuello"), cumplidas=0, no_cumplidas=4)

    adaptacion = completar_pausas(client, crear_ejercicio("Hombros"), cumplidas=1, no_cumplidas=0)

    assert adaptacion["observations"] == 1


def test_los_fallos_tecnicos_no_cuentan_como_incumplimiento(client, user_id):
    limitar_extensiones(user_id, 10)
    ejercicio_id = crear_ejercicio("Cuello")
    for tipo in ("NO_DETECTION", "TECHNICAL_ERROR", "NO_DETECTION"):
        pausa_id = pausa_lista(client, ejercicio_id)
        enviar(client, pausa_id, resultado(outcome=tipo, activity_fulfilled=False, repetitions_counted=0,
                                           sets_completed=0, active_seconds=0))

    adaptacion = completar_pausas(client, ejercicio_id, cumplidas=1, no_cumplidas=0)

    assert adaptacion["observations"] == 1 and adaptacion["compliance_rate"] == 1.0


def test_exige_autenticacion(client):
    pausa_id = pausa_lista(client)

    respuesta = TestClient(app).post(f"/api/v1/pauses/{pausa_id}/results", json=resultado())

    assert respuesta.status_code == 401
