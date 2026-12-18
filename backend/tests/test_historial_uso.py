import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app.main import app
from app.shared.database import engine, get_session
from app.shared.pagination import encode_cursor
from conftest import client_for, create_user, run

RUTA = "/api/v1/usage-events"
DESDE = "2026-10-09T14:30:00Z"
HASTA = "2026-10-09T15:00:00Z"
RANGO = {"from": DESDE, "to": HASTA}
PAQUETE = "com.app.ejemplo"


def insertar_evento(usuario, inicio=DESDE, *, paquete=PAQUETE, local=None, identificador=None):
    identificador = identificador or uuid.uuid4()
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion,
               fin_sesion, fecha_ocurrencia, segundos_uso, aperturas, version_configuracion,
               fecha_recepcion, intervencion_local_id)
           VALUES (:id, :usuario, :paquete, :inicio, '2026-10-09T15:00:00Z',
                   '2026-10-09T15:01:00Z', 0, 2, 7, '2026-10-09T12:03:04.123456-03:00', :local)""",
        id=identificador, usuario=usuario, paquete=paquete, inicio=inicio, local=local,
    )
    return str(identificador)


def consultar(client, **filtros):
    respuesta = client.get(RUTA, params=RANGO | filtros)
    assert respuesta.status_code == 200, respuesta.text
    assert set(respuesta.json()) == {"data", "pagination"}
    return respuesta.json()


def filas_persistidas():
    with engine.connect() as conexion:
        return conexion.execute(text("SELECT * FROM evento_uso ORDER BY evento_uso_id")).all()


@pytest.mark.parametrize("cabecera", [None, "Bearer token-invalido"])
def test_historial_exige_bearer(cabecera):
    cabeceras = {} if cabecera is None else {"Authorization": cabecera}
    respuesta = TestClient(app).get(RUTA, params=RANGO, headers=cabeceras)
    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["code"] == "UNAUTHENTICATED"


def test_historial_devuelve_eventos_originales_en_utc_sin_escrituras(client, user_id):
    local = uuid.uuid4()
    identificador = insertar_evento(user_id, local=local)
    originales = filas_persistidas()
    sentencias = []

    def registrar(conexion, cursor, sentencia, parametros, contexto, varios):
        sentencias.append(sentencia)

    event.listen(engine, "before_cursor_execute", registrar)
    try:
        pagina = consultar(client)
    finally:
        event.remove(engine, "before_cursor_execute", registrar)

    assert pagina == {
        "data": [{
            "event_id": identificador,
            "occurred_at": "2026-10-09T15:01:00Z",
            "app_package": PAQUETE,
            "session_started_at": DESDE,
            "session_ended_at": HASTA,
            "usage_seconds": 0,
            "openings": 2,
            "config_version": 7,
            "received_at": "2026-10-09T15:03:04.123456Z",
            "local_intervention_id": str(local),
        }],
        "pagination": {"has_more": False, "next_cursor": None},
    }
    assert sentencias and all(sql.lstrip().upper().startswith("SELECT ") for sql in sentencias)
    assert filas_persistidas() == originales


def test_historial_filtra_por_inicio_de_sesion_y_paquete(client, user_id):
    inferior = insertar_evento(user_id)
    insertar_evento(user_id, HASTA)
    insertar_evento(user_id, "2026-10-09T14:29:59.999999Z")
    otro_paquete = insertar_evento(user_id, paquete="com.app.otra")
    elementos = consultar(client)["data"]
    assert {evento["event_id"] for evento in elementos} == {inferior, otro_paquete}
    assert all("local_intervention_id" not in evento for evento in elementos)
    assert [evento["event_id"] for evento in consultar(client, app_package=PAQUETE)["data"]] == [inferior]
    assert consultar(client, app_package="com.app.ausente") == {
        "data": [], "pagination": {"has_more": False, "next_cursor": None},
    }


def test_historial_aisla_usuarios_con_filtros_y_cursores(client, user_id):
    propio = insertar_evento(user_id)
    otro_usuario = create_user()
    insertar_evento(otro_usuario, "2026-10-09T14:45:00Z")
    insertar_evento(otro_usuario, "2026-10-09T14:40:00Z")
    insertar_evento(otro_usuario, paquete="com.app.privada")
    cursor_ajeno = consultar(client_for(otro_usuario), app_package=PAQUETE, limit=1)["pagination"]["next_cursor"]
    assert cursor_ajeno
    assert [evento["event_id"] for evento in consultar(client, app_package=PAQUETE)["data"]] == [propio]
    assert [evento["event_id"] for evento in consultar(client, app_package=PAQUETE, cursor=cursor_ajeno)["data"]] == [propio]
    assert consultar(client, app_package="com.app.privada")["data"] == []


def test_historial_pagina_en_orden_descendente_con_desempate_unico(client, user_id):
    ids = [uuid.UUID(int=n) for n in (3, 1, 4, 2)]
    for identificador in ids:
        insertar_evento(user_id, identificador=identificador)
    reciente = insertar_evento(user_id, "2026-10-09T14:50:00.123456Z", identificador=uuid.UUID(int=5))

    primera = consultar(client, limit=2)
    assert consultar(client, limit=2) == primera
    segunda = consultar(client, limit=2, cursor=primera["pagination"]["next_cursor"])
    tercera = consultar(client, limit=2, cursor=segunda["pagination"]["next_cursor"])
    eventos = primera["data"] + segunda["data"] + tercera["data"]
    assert [evento["event_id"] for evento in eventos] == [reciente, *map(str, sorted(ids, reverse=True))]
    assert [pagina["pagination"]["has_more"] for pagina in (primera, segunda, tercera)] == [True, True, False]
    assert tercera["pagination"]["next_cursor"] is None


@pytest.mark.parametrize("limite", [1, 100])
def test_historial_acepta_los_limites_del_contrato(client, limite):
    assert consultar(client, limit=limite)["data"] == []


@pytest.mark.parametrize("campo", ["desde", "hasta", "app_packag", "limite"])
def test_historial_rechaza_parametros_no_declarados_en_la_consulta_http(client, campo):
    filtros = RANGO | {"app_package": PAQUETE, "limit": 1}
    respuesta = client.get(RUTA, params=filtros | {campo: DESDE})
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("paquete", ["com.example.app", "com.example.app_2", "android"])
def test_historial_acepta_paquetes_validos_y_filtra_por_nombre_exacto(client, user_id, paquete):
    assert consultar(client, app_package=paquete, limit=1) == {
        "data": [], "pagination": {"has_more": False, "next_cursor": None},
    }
    identificador = insertar_evento(user_id, paquete=paquete)
    insertar_evento(user_id, paquete=PAQUETE)
    assert [evento["event_id"] for evento in consultar(client, app_package=paquete)["data"]] == [identificador]


@pytest.mark.parametrize("paquete", [
    "", "   ", "...", "com..example", "com.example.", ".com.example", "com.2example",
    "com.example-app", "com.ejémplo", "com.example\n", "example",
])
def test_historial_rechaza_identificadores_de_paquete_invalidos(client, paquete):
    respuesta = client.get(RUTA, params=RANGO | {"app_package": paquete})
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("parametros", [
    {"from": DESDE}, {"to": HASTA}, RANGO | {"to": DESDE}, RANGO | {"from": HASTA, "to": DESDE},
    RANGO | {"from": "2026-10-09T14:30:00+00:00"}, RANGO | {"to": "incorrectoZ"},
    RANGO | {"limit": 0}, RANGO | {"limit": 101}, RANGO | {"limit": "1.0"}, RANGO | {"limit": "1.5"},
    RANGO | {"app_package": ""}, RANGO | {"app_package": "paquete inválido"}, RANGO | {"usuario_id": "otro"},
])
def test_historial_rechaza_parametros_invalidos(client, parametros):
    respuesta = client.get(RUTA, params=parametros)
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("cursor", [
    "", "!", encode_cursor("texto", uuid.UUID(int=1)),
    encode_cursor("2026-10-09T14:30:00", uuid.UUID(int=1)),
])
def test_historial_rechaza_cursores_invalidos(client, cursor):
    respuesta = client.get(RUTA, params=RANGO | {"cursor": cursor})
    assert respuesta.status_code == 400
    assert respuesta.json()["error"]["code"] == "INVALID_CURSOR"


def test_historial_conserva_el_error_interno_compartido(client, monkeypatch):
    def sesion_no_disponible():
        raise RuntimeError("Fallo simulado")

    monkeypatch.setitem(app.dependency_overrides, get_session, sesion_no_disponible)
    respuesta = TestClient(app, headers=client.headers, raise_server_exceptions=False).get(RUTA, params=RANGO)
    assert respuesta.status_code == 500
    assert respuesta.json()["error"]["code"] == "INTERNAL_ERROR"


@pytest.mark.parametrize("columna", ["segundos_uso", "aperturas", "version_configuracion"])
@pytest.mark.parametrize("valor", ["NaN", "Infinity", "-Infinity", "0.5", "-1"])
def test_postgres_rechaza_consumo_no_entero_o_no_finito(user_id, columna, valor):
    from sqlalchemy.exc import IntegrityError

    identificador = insertar_evento(user_id)
    with pytest.raises(IntegrityError) as error:
        run(f"UPDATE evento_uso SET {columna} = CAST(:valor AS numeric) WHERE evento_uso_id = :id",
            valor=valor, id=identificador)
    assert error.value.orig.sqlstate == "23514"


def test_postgres_respeta_minimos_y_serializa_enteros_grandes(client, user_id):
    from sqlalchemy.exc import IntegrityError

    identificador = insertar_evento(user_id)
    with pytest.raises(IntegrityError):
        run("UPDATE evento_uso SET version_configuracion = 0 WHERE evento_uso_id = :id", id=identificador)
    run("""UPDATE evento_uso SET segundos_uso = 0, aperturas = 0, version_configuracion = 1
            WHERE evento_uso_id = :id""", id=identificador)
    minimo = consultar(client)["data"][0]
    assert (minimo["usage_seconds"], minimo["openings"], minimo["config_version"]) == (0, 0, 1)

    grande = 2**80
    run("UPDATE evento_uso SET aperturas = :n, version_configuracion = :n WHERE evento_uso_id = :id",
        n=grande, id=identificador)
    maximo = consultar(client)["data"][0]
    assert (maximo["openings"], maximo["config_version"]) == (grande, grande)

    segundos = 2**31
    run("""UPDATE evento_uso SET segundos_uso = :segundos,
              inicio_sesion = fin_sesion - CAST(:segundos AS bigint) * interval '1 second'
            WHERE evento_uso_id = :id""", segundos=segundos, id=identificador)
    ampliado = consultar(client, **{"from": "1900-01-01T00:00:00Z"})["data"][0]
    assert ampliado["usage_seconds"] == segundos
