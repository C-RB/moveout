import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from queue import Queue
from threading import Event
from time import monotonic
from unittest.mock import Mock

import pytest
from alembic import command
from alembic.config import Config
from conftest import BACKEND, TEST_URL, client_for, conceder_ubicacion, crear_finalidad, create_user, run
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from test_contexts import ACTIVE_URL, EVENTS_URL, URL, body, create, event

from app.main import app
from app.modules.privacy.application.consent_service import ConsentService
from app.modules.privacy.domain.entities import ConsentEvent
from app.modules.privacy.domain.repositories import ConsentRepository
from app.modules.privacy.infrastructure.consent_repository import SqlConsentRepository
from app.shared import database
from app.shared.config import settings
from app.shared.database import engine

CONSENTIMIENTOS = "/api/v1/me/consents"
EVENTOS = CONSENTIMIENTOS + "/events"
AUTO = {"auto_activation": True, "location": {"latitude": 1, "longitude": 2, "radius_meters": 10}}
ANTES = "2026-03-01T00:00:00Z"
AHORA = "2026-04-01T00:00:00Z"
DESPUES = "2026-05-01T00:00:00Z"


def evento(estado="GRANTED", instante=AHORA, **cambios):
    return {
        "event_id": str(uuid.uuid4()), "occurred_at": instante, "state": estado,
        "purpose_code": "LOCATION", "text_version": "1", **cambios,
    }


def registrar(client, datos):
    respuesta = client.post(EVENTOS, json=datos)
    assert respuesta.status_code == 200, respuesta.json()
    return respuesta.json()["data"]


def revision(user_id):
    with engine.connect() as conexion:
        return conexion.scalar(text("""
            SELECT version_configuracion FROM version_configuracion_usuario WHERE usuario_id = :id
        """), {"id": user_id})


def cantidad():
    with engine.connect() as conexion:
        return conexion.scalar(text("SELECT count(*) FROM consentimiento"))


def activar(client, contexto, source="LOCATION", **cambios):
    datos = event(context_id=contexto["id"], source=source, **cambios)
    assert client.post(EVENTS_URL, json=datos).status_code == 200
    return datos


@pytest.mark.parametrize("nuevo, vigente", [(True, True), (False, True), (True, False)])
def test_servicio_solo_desactiva_por_revocacion_nueva_y_vigente(nuevo, vigente):
    repositorio = Mock(spec=ConsentRepository)
    commit = Mock()
    fecha = datetime.fromisoformat(AHORA)
    revocacion = ConsentEvent(uuid.uuid4(), uuid.uuid4(), "LOCATION", "1", "REVOKED", fecha)
    repositorio.insertar.return_value = fecha if nuevo else None
    repositorio.buscar.return_value = (revocacion, fecha)
    repositorio.vigentes.return_value = [revocacion if vigente else ConsentEvent(
        uuid.uuid4(), revocacion.user_id, "LOCATION", "1", "GRANTED", datetime.fromisoformat(DESPUES)
    )]
    ack, estado = ConsentService(repositorio, commit).registrar(revocacion)
    assert estado == ("REVOKED" if vigente else "GRANTED")
    assert ack.status == ("ACCEPTED" if nuevo else "DUPLICATE")
    assert repositorio.desactivar_ubicacion.call_count == int(nuevo and vigente)
    assert repositorio.retirar_seleccion_anterior.call_count == int(nuevo and not vigente)
    assert commit.call_count == int(nuevo)


def test_exige_autenticacion():
    anonimo = TestClient(app)
    assert anonimo.get(CONSENTIMIENTOS).status_code == 401
    assert anonimo.post(EVENTOS, json=evento()).status_code == 401


def test_consulta_solo_vigentes_propios_y_conserva_historial(client):
    crear_finalidad()
    crear_finalidad("OTRA")
    assert client.get(CONSENTIMIENTOS).json() == {"data": []}
    concesion = evento()
    resultado = registrar(client, concesion)
    recepcion = resultado["ack"]["received_at"]
    assert datetime.fromisoformat(recepcion).utcoffset().total_seconds() == 0
    assert resultado == {"effective_state": "GRANTED", "ack": {
        "event_id": concesion["event_id"], "status": "ACCEPTED", "received_at": recepcion,
    }}
    revocacion = evento("REVOKED", DESPUES)
    registrar(client, revocacion)
    otra = evento(purpose_code="OTRA")
    registrar(client, otra)
    ajeno = client_for(create_user())
    assert ajeno.get(CONSENTIMIENTOS).json() == {"data": []}
    registrar(ajeno, evento())
    assert client.get(CONSENTIMIENTOS).json() == {"data": [
        {k: v for k, v in datos.items() if k != "event_id"} for datos in (revocacion, otra)
    ]}
    resultado["ack"]["status"] = "DUPLICATE"
    resultado["effective_state"] = "REVOKED"
    assert registrar(client, concesion) == resultado
    assert cantidad() == 4


@pytest.mark.parametrize("cambio", [
    {"purpose_code": "OTRA"}, {"text_version": "2"}, {"text_version": 1},
    {"event_id": "mal"}, {"event_id": uuid.uuid4().hex}, {"state": "YES"},
    {"occurred_at": 42}, {"occurred_at": AHORA[:-1]}, {"occurred_at": AHORA[:-1] + "+02:00"},
    {"user_id": str(uuid.uuid4())}, {"purpose_code": "a\x00b"},
    *evento().keys(),
])
def test_rechaza_eventos_invalidos(client, cambio):
    crear_finalidad()
    datos = evento()
    if isinstance(cambio, str):
        del datos[cambio]
    else:
        datos.update(cambio)
    respuesta = client.post(EVENTOS, json=datos)
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"
    assert cantidad() == 0


def test_conflicto_por_contenido_o_propietario(client):
    crear_finalidad()
    datos = evento()
    registrar(client, datos)
    for solicitante, cambios in [
        (client, {"state": "REVOKED"}), (client, {"occurred_at": ANTES}),
        (client, {"text_version": "2"}), (client_for(create_user()), {}),
    ]:
        respuesta = solicitante.post(EVENTOS, json=datos | cambios)
        assert respuesta.status_code == 409
        assert respuesta.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert cantidad() == 1


def test_desempata_por_revocacion_y_luego_uuid(client):
    crear_finalidad()
    crear_finalidad(version="2")
    for numero, estado, version in [(2, "REVOKED", "2"), (3, "GRANTED", "1"), (1, "REVOKED", "1")]:
        datos = evento(estado, event_id=str(uuid.UUID(int=numero)), text_version=version)
        assert registrar(client, datos)["effective_state"] == "REVOKED"
    assert client.get(CONSENTIMIENTOS).json()["data"][0]["text_version"] == "2"
    assert cantidad() == 3


def test_revoca_solo_automaticos_propios_y_sube_una_revision(client, user_id, con_ubicacion):
    otro = create_user()
    conceder_ubicacion(otro)
    ajeno = client_for(otro)
    externo = create(ajeno, **AUTO)
    activar(ajeno, externo)
    casa = create(client, **AUTO)
    oficina = create(client, name="Oficina", **AUTO)
    manual = create(client, name="Manual")
    activar(client, casa)
    datos = evento("REVOKED")
    assert registrar(client, datos)["effective_state"] == "REVOKED"
    assert registrar(client, datos)["ack"]["status"] == "DUPLICATE"
    registrar(client, evento("REVOKED", DESPUES))
    assert revision(user_id) == 6
    assert client.get(ACTIVE_URL).json()["data"] == {
        "source": None, "context_id": None, "occurred_at": None,
    }
    actuales = {c["id"]: c for c in client.get(URL).json()["data"]}
    assert actuales[manual["id"]] == manual
    for anterior in (casa, oficina):
        actual = actuales[anterior["id"]]
        assert datetime.fromisoformat(actual["updated_at"]) > datetime.fromisoformat(anterior["updated_at"])
        assert actual == anterior | {
            "auto_activation": False, "version": 2, "updated_at": actual["updated_at"],
        }
    assert ajeno.get(URL).json()["data"] == [externo]
    assert ajeno.get(ACTIVE_URL).json()["data"]["context_id"] == externo["id"]
    assert revision(otro) == 3


def test_conserva_seleccion_manual_y_revision_previa(client, user_id, con_ubicacion):
    casa = create(client, **AUTO)
    activar(client, casa, source="MANUAL")
    run("UPDATE version_configuracion_usuario SET version_configuracion = 7 WHERE usuario_id = :id", id=user_id)
    registrar(client, evento("REVOKED"))
    assert revision(user_id) == 8
    assert client.get(ACTIVE_URL).json()["data"]["context_id"] == casa["id"]


def test_exige_concesion_para_automatizar_pero_no_para_seleccion_manual(client, user_id):
    crear_finalidad()
    assert client.post(URL, json=body(**AUTO)).status_code == 422
    casa = create(client)
    activar(client, casa, source="MANUAL")
    registrar(client, evento("REVOKED"))
    assert revision(user_id) == 3
    respuesta = client.patch(f"{URL}/{casa['id']}", json=AUTO, headers={"If-Match": '"1"'})
    assert respuesta.status_code == 422


def test_reconcesion_no_restaura_ni_admite_activaciones_antiguas(client, user_id, con_ubicacion):
    solicitud = body(**AUTO)
    casa = client.post(URL, json=solicitud).json()["data"]
    antigua = activar(client, casa, occurred_at=ANTES)
    revocacion = evento("REVOKED")
    registrar(client, revocacion)
    registrar(client, evento("GRANTED", DESPUES))
    vigente, = client.get(URL).json()["data"]
    previa = revision(user_id)
    respuesta = client.post(URL, json=solicitud)
    assert respuesta.status_code == 200
    assert respuesta.json()["data"] == vigente
    assert vigente["auto_activation"] is False
    assert client.get(URL).json()["data"] == [vigente]
    assert revision(user_id) == previa
    ruta = f"{URL}/{casa['id']}"
    assert client.patch(ruta, json={"auto_activation": True}, headers={"If-Match": '"2"'}).status_code == 200
    assert client.post(EVENTS_URL, json=antigua).json()["data"]["status"] == "DUPLICATE"
    for instante in (ANTES, DESPUES):
        datos = antigua | {"occurred_at": instante, "event_id": str(uuid.uuid4())}
        assert client.post(EVENTS_URL, json=datos).status_code == 409
    assert client.get(ACTIVE_URL).json()["data"]["context_id"] is None
    activar(client, casa)
    for datos in (revocacion, evento("REVOKED", ANTES)):
        assert registrar(client, datos)["effective_state"] == "GRANTED"
    assert client.get(ACTIVE_URL).json()["data"]["context_id"] == casa["id"]
    assert client.get(URL).json()["data"][0]["auto_activation"] is True
    assert revision(user_id) == 6


def test_revocacion_se_revierte_completa_si_falla(client, user_id, con_ubicacion, monkeypatch):
    casa = create(client, **AUTO)
    activar(client, casa)
    desactivar = SqlConsentRepository.desactivar_ubicacion

    def fallar(repositorio, usuario):
        desactivar(repositorio, usuario)
        raise RuntimeError("fallo antes del commit")

    monkeypatch.setattr(SqlConsentRepository, "desactivar_ubicacion", fallar)
    with pytest.raises(RuntimeError, match="fallo antes del commit"):
        client.post(EVENTOS, json=evento("REVOKED"))
    assert cantidad() == 1
    assert revision(user_id) == 3
    assert client.get(URL).json()["data"] == [casa]
    assert client.get(ACTIVE_URL).json()["data"]["context_id"] == casa["id"]


@pytest.fixture
def competir(monkeypatch):
    insertar = SqlConsentRepository.insertar
    bloqueador = Queue()
    liberar = Event()

    def insertar_y_esperar(repositorio, datos):
        recepcion = insertar(repositorio, datos)
        if recepcion is not None:
            bloqueador.put(repositorio._session.scalar(text("SELECT pg_backend_pid()")))
            assert liberar.wait(10)
        return recepcion

    monkeypatch.setattr(SqlConsentRepository, "insertar", insertar_y_esperar)

    def ejecutar(primera, segunda, tipo="advisory"):
        with ThreadPoolExecutor(2) as grupo, engine.connect() as conexion:
            uno = grupo.submit(primera)
            try:
                pid = bloqueador.get(timeout=5)
                dos = grupo.submit(segunda)
                limite = monotonic() + 5
                while not conexion.scalar(text("""
                    SELECT EXISTS (SELECT FROM pg_locks WHERE NOT granted
                        AND locktype = :tipo AND :pid = ANY(pg_blocking_pids(pid)))
                """), {"tipo": tipo, "pid": pid}):
                    assert not dos.done() and monotonic() < limite, "No hubo contención en PostgreSQL"
            finally:
                liberar.set()
            return uno.result(), dos.result()

    return ejecutar


@pytest.mark.parametrize("caso", ["identico", "incompatible", "otro_usuario"])
def test_uuid_simultaneo_se_inserta_una_vez(user_id, caso, competir):
    crear_finalidad()
    datos = evento()
    segundo = create_user() if caso == "otro_usuario" else user_id
    cambios = {"state": "REVOKED"} if caso == "incompatible" else {}
    respuestas = competir(
        lambda: client_for(user_id).post(EVENTOS, json=datos),
        lambda: client_for(segundo).post(EVENTOS, json=datos | cambios),
        "transactionid" if caso == "otro_usuario" else "advisory",
    )
    assert cantidad() == 1
    assert respuestas[0].status_code == 200
    if caso == "identico":
        acuses = [r.json()["data"]["ack"] for r in respuestas]
        assert {a["status"] for a in acuses} == {"ACCEPTED", "DUPLICATE"}
        assert acuses[0]["received_at"] == acuses[1]["received_at"]
    else:
        assert respuestas[1].status_code == 409
        assert respuestas[1].json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


@pytest.mark.parametrize("operacion, esperado", [
    ("crear", 422), ("modificar", 412), ("eliminar", 412), ("activar", 409),
])
def test_revocacion_concurrente_se_serializa_con_contextos(
    client, user_id, con_ubicacion, operacion, esperado, competir
):
    casa = create(client, **AUTO)
    ruta = f"{URL}/{casa['id']}"
    version = {"If-Match": '"1"'}
    otro = client_for(user_id)
    solicitudes = {
        "crear": lambda: otro.post(URL, json=body(name="Otra", **AUTO)),
        "modificar": lambda: otro.patch(ruta, json={"name": "Otra"}, headers=version),
        "eliminar": lambda: otro.delete(ruta, headers=version),
        "activar": lambda: otro.post(EVENTS_URL, json=event(context_id=casa["id"], source="LOCATION")),
    }
    respuestas = competir(lambda: client.post(EVENTOS, json=evento("REVOKED")), solicitudes[operacion])
    assert [r.status_code for r in respuestas] == [200, esperado]
    assert revision(user_id) == 3
    actual, = client.get(URL).json()["data"]
    assert actual == casa | {"auto_activation": False, "version": 2, "updated_at": actual["updated_at"]}
    assert client.get(ACTIVE_URL).json()["data"]["context_id"] is None


def test_reintento_historico_no_inventa_recepcion(client, user_id, con_ubicacion):
    run("UPDATE consentimiento SET fecha_recepcion = NULL")
    with engine.connect() as conexion:
        identificador = conexion.scalar(text("SELECT consentimiento_id FROM consentimiento"))
    datos = evento(instante="2026-01-01T00:00:00Z", event_id=str(identificador))
    respuesta = client.post(EVENTOS, json=datos)
    assert respuesta.status_code == 409
    error = respuesta.json()["error"]
    assert error["code"] == "INVALID_STATE"
    assert error["details"] == [{"field": "received_at", "issue": "unknown_historical_receipt"}]
    with engine.connect() as conexion:
        assert conexion.execute(text("SELECT fecha_recepcion FROM consentimiento")).scalar_one() is None


def test_reintento_con_reloj_adelantado_no_reactiva_tras_revocar(client, con_ubicacion):
    casa = create(client, **AUTO)
    antigua = activar(client, casa, occurred_at="2026-10-01T00:00:00Z")
    assert client.post(EVENTS_URL, json=antigua).json()["data"]["status"] == "DUPLICATE"
    registrar(client, evento("REVOKED"))
    registrar(client, evento("GRANTED", DESPUES))
    respuesta = client.patch(f"{URL}/{casa['id']}", json=AUTO, headers={"If-Match": '"2"'})
    assert respuesta.status_code == 200
    assert client.post(EVENTS_URL, json=antigua).json()["data"]["status"] == "DUPLICATE"
    assert client.get(ACTIVE_URL).json()["data"]["context_id"] is None


@pytest.fixture
def base_0003(monkeypatch):
    config = Config(BACKEND / "alembic.ini")
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    url = TEST_URL.update_query_dict({"options": "-csearch_path=prueba_migracion"})
    monkeypatch.setattr(settings, "database_url", url.render_as_string(hide_password=False))
    motor = create_engine(url)
    run("CREATE SCHEMA prueba_migracion")
    try:
        command.upgrade(config, "0003")
        monkeypatch.setattr(database, "SessionLocal", sessionmaker(motor, expire_on_commit=False))
        yield config, motor
    finally:
        motor.dispose()
        run("DROP SCHEMA prueba_migracion CASCADE")


def test_completa_preferencias_de_cuentas_anteriores(base_0003):
    config, motor = base_0003
    with motor.begin() as conexion:
        usuario = conexion.scalar(text("""
            INSERT INTO usuario (usuario_id, email, password_hash)
            VALUES (gen_random_uuid(), 'cuenta@example.com', 'prueba') RETURNING usuario_id
        """))
    command.upgrade(config, "head")
    with motor.connect() as conexion:
        assert conexion.execute(text("""
            SELECT c.zona_horaria, c.nivel_intervencion, v.version_configuracion
            FROM configuracion c JOIN version_configuracion_usuario v USING (usuario_id)
            WHERE c.usuario_id = :usuario
        """), {"usuario": usuario}).one() == ("America/Santiago", "SUAVE", 1)


def test_publica_finalidad_de_ubicacion_en_una_base_migrada(base_0003):
    config, motor = base_0003
    command.upgrade(config, "head")
    with motor.connect() as conexion:
        finalidad = conexion.execute(text("""
            SELECT f.opcional, v.version_texto, t.tipo_dato
            FROM finalidad f JOIN finalidad_version v USING (codigo_finalidad)
            JOIN finalidad_version_tipo_dato t USING (codigo_finalidad, version_texto)
            WHERE f.codigo_finalidad = 'LOCATION' AND v.version_texto = '2026-12-17'
        """)).one()
    assert finalidad == (True, "2026-12-17", "Coordenadas de contexto")


def test_migra_desde_0003_sin_fabricar_recepcion(base_0003):
    config, motor = base_0003
    with motor.begin() as conexion:
        conexion.execute(text("""
            INSERT INTO usuario (usuario_id, email, password_hash)
            VALUES (gen_random_uuid(), 'historico@example.com', 'x'),
                   (gen_random_uuid(), 'revocado@example.com', 'x')
        """))
        conexion.execute(text("INSERT INTO finalidad VALUES ('LOCATION', true)"))
        conexion.execute(text("""
            INSERT INTO finalidad_version (codigo_finalidad, version_texto, texto, duracion)
            VALUES ('LOCATION', '1', 'Texto', 'Un día')
        """))
        conexion.execute(text("""
            INSERT INTO consentimiento
            SELECT gen_random_uuid(), usuario_id, 'LOCATION', '1', 'GRANTED', now() - interval '1 day'
            FROM usuario
        """))
        conexion.execute(text("""
            INSERT INTO consentimiento
            SELECT gen_random_uuid(), usuario_id, 'LOCATION', '1', 'REVOKED', now()
            FROM usuario WHERE email = 'revocado@example.com'
        """))
        conexion.execute(text("""
            INSERT INTO usuario (usuario_id, email, password_hash)
            VALUES (gen_random_uuid(), 'manual@example.com', 'x'),
                   (gen_random_uuid(), 'futuro@example.com', 'x')
        """))
        conexion.execute(text("""
            INSERT INTO consentimiento SELECT gen_random_uuid(), usuario_id, 'LOCATION', '1',
                'GRANTED', '2099-01-01' FROM usuario WHERE email = 'futuro@example.com'
        """))
        conexion.execute(text("""
            INSERT INTO contexto (contexto_id, usuario_id, nombre, icono, activacion_automatica)
            SELECT gen_random_uuid(), usuario_id, email, 'home', true FROM usuario
        """))
        conexion.execute(text("INSERT INTO ubicacion SELECT contexto_id, 1, 2, 10 FROM contexto"))
        conexion.execute(text("""
            INSERT INTO contexto_activo (usuario_id, contexto_id, origen, evento_id, fecha_ocurrencia)
            SELECT usuario_id, contexto_id, CASE WHEN nombre LIKE 'manual%' THEN 'MANUAL'
            ELSE 'LOCATION' END, gen_random_uuid(), now() FROM contexto
        """))
    command.upgrade(config, "0004")
    with motor.begin() as conexion:
        assert conexion.scalar(text("SELECT version_num FROM alembic_version")) == "0004"
        assert conexion.scalar(text("SELECT count(*) FROM consentimiento WHERE fecha_recepcion IS NULL")) == 4
        assert conexion.scalars(text("SELECT nombre FROM contexto WHERE activacion_automatica")).all() == [
            "historico@example.com"
        ]
        assert conexion.scalar(text("SELECT count(*) FROM ubicacion")) == 4
        assert conexion.execute(text("""
            SELECT c.nombre, a.origen FROM contexto_activo a JOIN contexto c USING (contexto_id)
            JOIN operacion_idempotente o ON o.usuario_id = a.usuario_id AND o.operacion_id = a.evento_id
            WHERE o.fecha_creacion = a.fecha_recepcion
              AND o.huella = huella_contexto(a.evento_id, a.contexto_id, a.origen, a.fecha_ocurrencia)
            ORDER BY c.nombre
        """)).all() == [("historico@example.com", "LOCATION"), ("manual@example.com", "MANUAL")]
        assert conexion.scalar(text("SELECT count(*) FROM operacion_idempotente")) == 4
        assert conexion.scalars(text("""
            SELECT version_configuracion FROM version_configuracion_usuario
        """)).all() == [2, 2, 2]


@pytest.mark.parametrize("eje", ["latitude", "longitude"])
@pytest.mark.parametrize(("original", "persistida"), [
    (1.234567, 1.234567),
    (1.23456749, 1.234567),
    (1.2345674999999998, 1.234568),
    (1.2345675, 1.234568),
    (1.2345675000000003, 1.234568),
    (-1.2345675, -1.234568),
])
def test_reintento_migrado_exige_la_coordenada_persistida(base_0003, eje, original, persistida):
    config, motor = base_0003
    usuario, contexto = uuid.uuid4(), uuid.uuid4()
    ubicacion = {"latitude": 0, "longitude": 0, "radius_meters": 10, eje: original}
    datos = body(location=ubicacion)
    parametros = {"usuario": usuario, "contexto": contexto, "operacion": datos["operation_id"], **ubicacion}
    with motor.begin() as conexion:
        conexion.execute(text("""
            INSERT INTO usuario (usuario_id, email, password_hash)
            VALUES (:usuario, 'historico@example.com', 'x')
        """), parametros)
        conexion.execute(text("""
            INSERT INTO contexto (contexto_id, usuario_id, nombre, icono)
            VALUES (:contexto, :usuario, 'Casa', 'home')
        """), parametros)
        conexion.execute(text("""
            INSERT INTO ubicacion (contexto_id, latitud, longitud, radio_metros)
            VALUES (:contexto, CAST(:latitude AS double precision),
                    CAST(:longitude AS double precision), :radius_meters)
        """), parametros)
        conexion.execute(text("""
            INSERT INTO contexto_tipo_actividad (contexto_id, tipo_actividad)
            VALUES (:contexto, 'ESTIRAMIENTO')
        """), parametros)
        conexion.execute(text("""
            INSERT INTO operacion_idempotente (usuario_id, operacion_id, tipo_operacion, recurso_id)
            VALUES (:usuario, :operacion, 'CONTEXT_CREATE', :contexto)
        """), parametros)

    command.upgrade(config, "head")
    with client_for(usuario) as cliente:
        guardado, = cliente.get(URL).json()["data"]
        assert guardado["id"] == str(contexto)
        assert guardado["version"] == 1
        assert guardado["location"][eje] == persistida
        for solicitado in (original, persistida, round(persistida - 0.0000001, 9), 9.876543):
            respuesta = cliente.post(URL, json=datos | {"location": ubicacion | {eje: solicitado}})
            if solicitado == persistida:
                assert respuesta.status_code == 200
                assert respuesta.json()["data"] == guardado
            else:
                assert respuesta.status_code == 409
                assert respuesta.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
        assert cliente.get(URL).json()["data"] == [guardado]
    with motor.connect() as conexion:
        assert conexion.execute(text("""
            SELECT recurso_id, huella_creacion_reconstruida FROM operacion_idempotente
        """)).one() == (contexto, True)
        assert conexion.scalar(text("""
            SELECT version_configuracion FROM version_configuracion_usuario WHERE usuario_id = :usuario
        """), parametros) == 1


def test_sube_revision_si_solo_queda_la_seleccion_por_ubicacion(client, user_id, con_ubicacion):
    casa = create(client, **AUTO)
    activar(client, casa)
    respuesta = client.patch(
        f"{URL}/{casa['id']}", json={"auto_activation": False}, headers={"If-Match": '"1"'}
    )
    assert respuesta.status_code == 200
    registrar(client, evento("REVOKED"))
    assert revision(user_id) == 5
    assert client.get(URL).json()["data"] == [respuesta.json()["data"]]
    assert client.get(ACTIVE_URL).json()["data"]["source"] is None


def test_revocar_otra_finalidad_no_afecta_ubicacion(client, user_id, con_ubicacion):
    crear_finalidad("OTRA")
    casa = create(client, **AUTO)
    activar(client, casa)
    registrar(client, evento("REVOKED", purpose_code="OTRA"))
    assert revision(user_id) == 3
    assert client.get(URL).json()["data"] == [casa]
    assert client.get(ACTIVE_URL).json()["data"]["context_id"] == casa["id"]


def test_automatizacion_preexistente_sin_concesion_no_permite_activar(client, user_id):
    casa = create(client, location=AUTO["location"])
    run("UPDATE contexto SET activacion_automatica = true WHERE usuario_id = :id", id=user_id)
    datos = event(context_id=casa["id"], source="LOCATION")
    assert client.post(EVENTS_URL, json=datos).status_code == 409
    assert client.get(ACTIVE_URL).json()["data"]["source"] is None


FUTURO = "2099-01-01T00:00:00Z"


def test_h01_una_concesion_futura_no_bloquea_revocaciones(client, con_ubicacion):
    casa = create(client, **AUTO)
    respuesta = client.post(EVENTOS, json=evento(instante=FUTURO))
    assert respuesta.status_code == 422
    assert registrar(client, evento("REVOKED"))["effective_state"] == "REVOKED"
    actual, = client.get(URL).json()["data"]
    assert actual["id"] == casa["id"] and actual["auto_activation"] is False


def test_h01_revocacion_adelantada_conserva_original_sin_bloquear_el_futuro(client, con_ubicacion):
    datos = evento("REVOKED", FUTURO)
    acuse = registrar(client, datos)["ack"]
    assert client.get(CONSENTIMIENTOS).json()["data"][0]["occurred_at"] == FUTURO
    assert registrar(client, datos)["ack"] == acuse | {"status": "DUPLICATE"}
    with engine.connect() as conexion:
        ahora = conexion.scalar(text("SELECT now()")).isoformat().replace("+00:00", "Z")
    assert registrar(client, evento(instante=ahora))["effective_state"] == "GRANTED"


@pytest.mark.parametrize("origen", ["MANUAL", "LOCATION"])
def test_h03_evento_futuro_con_uuid_desconocido_no_desplaza_selecciones(client, con_ubicacion, origen):
    casa = create(client, **AUTO)
    datos = event(context_id=casa["id"], source=origen, occurred_at=FUTURO)
    assert client.post(EVENTS_URL, json=datos).status_code == 422
    activar(client, casa, source="MANUAL")
    assert client.get(ACTIVE_URL).json()["data"]["source"] == "MANUAL"


@pytest.mark.parametrize("instante", [ANTES, AHORA])
def test_h04_activacion_exige_concesion_estrictamente_anterior(client, instante):
    crear_finalidad()
    registrar(client, evento())
    casa = create(client, **AUTO)
    datos = event(context_id=casa["id"], source="LOCATION", occurred_at=instante)
    assert client.post(EVENTS_URL, json=datos).status_code == 409
    activar(client, casa, occurred_at=DESPUES)


@pytest.mark.parametrize("origen", ["MANUAL", "LOCATION"])
def test_h05_reintento_tras_cambio_y_eliminacion_conserva_acuse(client, user_id, con_ubicacion, origen):
    casa = create(client, **AUTO)
    datos = event(context_id=casa["id"], source=origen, occurred_at=ANTES)
    acuse = client.post(EVENTS_URL, json=datos).json()["data"]
    assert client.post(EVENTS_URL, json=event(occurred_at=AHORA)).status_code == 200
    assert client.delete(f"{URL}/{casa['id']}", headers={"If-Match": '"1"'}).status_code == 204
    previa = revision(user_id)
    assert client.post(EVENTS_URL, json=datos).json() == {"data": acuse | {"status": "DUPLICATE"}}
    for cambios in ({"context_id": None}, {"occurred_at": AHORA},
                    {"source": "LOCATION" if origen == "MANUAL" else "MANUAL"}):
        assert client.post(EVENTS_URL, json=datos | cambios).status_code == 409
    assert revision(user_id) == previa
    assert client.get(ACTIVE_URL).json()["data"]["occurred_at"] == AHORA


def test_h06_revision_sigue_cambios_efectivos_y_omite_reintentos(client, user_id):
    solicitud = body()
    casa = client.post(URL, json=solicitud).json()["data"]
    assert revision(user_id) == 2
    assert client.post(URL, json=solicitud).status_code == 200
    ruta = f"{URL}/{casa['id']}"
    version = {"If-Match": '"1"'}
    assert client.patch(ruta, json={"name": "Casa"}, headers=version).status_code == 200
    assert revision(user_id) == 2
    assert client.patch(ruta, json={"name": "Otra"}, headers=version).status_code == 200
    assert revision(user_id) == 3
    activar(client, casa, source="MANUAL", occurred_at=AHORA)
    assert revision(user_id) == 4
    atrasado = event(context_id=casa["id"], occurred_at=ANTES)
    acuse = client.post(EVENTS_URL, json=atrasado).json()["data"]
    assert client.post(EVENTS_URL, json=atrasado).json()["data"] == acuse | {"status": "DUPLICATE"}
    assert revision(user_id) == 4
    assert client.delete(ruta, headers={"If-Match": '"2"'}).status_code == 204
    assert revision(user_id) == 5


def test_h07_discrepancia_de_cabeceras_queda_documentada(client):
    assert client.get(CONSENTIMIENTOS, headers={"Accept": "text/plain"}).status_code == 200
    documento = BACKEND.parent / "docs" / "consentimientos.md"
    assert documento.exists()
    assert all(campo in documento.read_text() for campo in ("Accept", "Content-Type", "H07"))


@pytest.mark.parametrize("origen, instante, retirar", [
    ("LOCATION", ANTES, True),
    ("LOCATION", DESPUES, True),
    ("LOCATION", "2026-06-01T00:00:00Z", False),
    ("MANUAL", ANTES, False),
])
def test_revocacion_tardia_reconcilia_solo_selecciones_fuera_del_periodo(
    client, user_id, con_ubicacion, origen, instante, retirar
):
    casa = create(client, **AUTO)
    datos = activar(client, casa, source=origen, occurred_at=instante)
    anterior = client.get(ACTIVE_URL).json()["data"]
    registrar(client, evento("GRANTED", DESPUES))
    revocacion = evento("REVOKED", AHORA)
    assert registrar(client, revocacion)["effective_state"] == "GRANTED"
    assert registrar(client, revocacion)["ack"]["status"] == "DUPLICATE"
    assert client.post(EVENTS_URL, json=datos).json()["data"]["status"] == "DUPLICATE"
    vacia = {"context_id": None, "source": None, "occurred_at": None}
    assert client.get(ACTIVE_URL).json()["data"] == (vacia if retirar else anterior)
    assert client.get(URL).json()["data"] == [casa]
    assert revision(user_id) == (4 if retirar else 3)


@pytest.mark.parametrize("ruta", [EVENTOS, EVENTS_URL])
def test_rechaza_perdida_de_precision_antes_de_comparar_uuid(client, ruta):
    crear_finalidad()
    datos = evento() if ruta == EVENTOS else event()
    base = "2025-01-06T00:00:00.123456"
    datos["occurred_at"] = base + "Z"
    original = client.post(ruta, json=datos).json()["data"]
    for fraccion in ("1", "9", "001"):
        respuesta = client.post(ruta, json=datos | {"occurred_at": base + fraccion + "Z"})
        assert respuesta.status_code == 422
        assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"
    repetido = client.post(ruta, json=datos | {"occurred_at": base + "000Z"}).json()["data"]
    assert repetido.get("ack", repetido) == original.get("ack", original) | {"status": "DUPLICATE"}


def test_coordenadas_equivalentes_no_cambian_versiones(client, user_id):
    ubicacion = {"latitude": 1, "longitude": -2, "radius_meters": 10}
    casa = create(client, location=ubicacion)
    ruta = f"{URL}/{casa['id']}"

    def cambiar(latitud, longitud, version):
        return client.patch(ruta, headers={"If-Match": f'"{version}"'}, json={
            "location": ubicacion | {"latitude": latitud, "longitude": longitud}
        }).json()["data"]

    assert cambiar(1.0000001, -2.0000004, 1) == casa
    assert revision(user_id) == 2
    nueva = cambiar(1.0000005, -2.0000005, 1)
    assert nueva["location"] == ubicacion | {"latitude": 1.000001, "longitude": -2.000001}
    assert cambiar(1.0000005, -2.0000005, 2) == nueva
    assert revision(user_id) == 3


def test_migracion_reserva_uuid_sin_inventar_huella_tras_eliminar_contexto(base_0003):
    config, motor = base_0003
    usuario, contexto = uuid.uuid4(), uuid.uuid4()
    datos = event(context_id=str(contexto), occurred_at=ANTES)
    with motor.begin() as conexion:
        parametros = {"u": usuario, "c": contexto, "id": datos["event_id"], "fecha": ANTES}
        conexion.execute(text("""
            INSERT INTO usuario (usuario_id, email, password_hash) VALUES (:u, 'a@example.com', 'x')
        """), parametros)
        conexion.execute(text("""
            INSERT INTO contexto (contexto_id, usuario_id, nombre, icono) VALUES (:c, :u, 'Casa', 'home')
        """), parametros)
        conexion.execute(text("""
            INSERT INTO contexto_activo (usuario_id, contexto_id, origen, evento_id, fecha_ocurrencia)
            VALUES (:u, :c, 'MANUAL', :id, :fecha)
        """), parametros)
        conexion.execute(text("DELETE FROM contexto WHERE contexto_id = :c"), parametros)
    command.upgrade(config, "head")
    cliente = client_for(usuario)
    for contexto_id in (None, str(contexto)):
        respuesta = cliente.post(EVENTS_URL, json=datos | {"context_id": contexto_id})
        assert respuesta.status_code == 409
        assert respuesta.json()["error"]["code"] == "INVALID_STATE"
    with motor.connect() as conexion:
        assert conexion.execute(text("""
            SELECT huella, fecha_creacion = fecha_recepcion FROM operacion_idempotente
            JOIN contexto_activo USING (usuario_id)
        """)).one() == (None, True)


def test_precision_invalida_no_crea_un_empate_con_la_revocacion(client):
    crear_finalidad()
    base = "2025-01-02T00:00:00."
    registrar(client, evento("REVOKED", base + "123456Z"))
    concesion = evento("GRANTED", base + "1234569Z")
    assert client.post(EVENTOS, json=concesion).status_code == 422
    assert cantidad() == 1
    concesion["occurred_at"] = base + "123457Z"
    assert registrar(client, concesion)["effective_state"] == "GRANTED"


def test_reintento_de_creacion_con_coordenadas_redondeadas(client, user_id):
    datos = body(location={"latitude": -0.0000005, "longitude": 0.0000005, "radius_meters": 10})
    casa = client.post(URL, json=datos).json()["data"]
    assert casa["location"] == {"latitude": -0.000001, "longitude": 0.000001, "radius_meters": 10}
    assert client.post(URL, json=datos).json()["data"] == casa
    assert revision(user_id) == 2


@pytest.mark.parametrize("cambio", ["edicion", "revocacion", "eliminacion"])
@pytest.mark.parametrize("identico", [True, False])
def test_identidad_de_creacion_independiente_del_contexto(
    client, user_id, con_ubicacion, cambio, identico
):
    datos = body(**AUTO)
    casa = create(client, **datos)
    ruta = f"{URL}/{casa['id']}"
    version = {"If-Match": '"1"'}
    alteracion = {"name": "Oficina"}
    if cambio == "edicion":
        assert client.patch(ruta, json=alteracion, headers=version).status_code == 200
    elif cambio == "revocacion":
        activar(client, casa, occurred_at=ANTES)
        registrar(client, evento("REVOKED"))
        alteracion = {"auto_activation": False}
    else:
        assert client.delete(ruta, headers=version).status_code == 204

    anteriores = client.get(URL).json()["data"]
    previa = revision(user_id)
    respuesta = client.post(URL, json=datos if identico else datos | alteracion)
    if identico and cambio != "eliminacion":
        assert respuesta.status_code == 200, respuesta.json()
        assert respuesta.json()["data"] == anteriores[0]
        assert anteriores[0]["id"] == casa["id"]
        assert anteriores[0]["version"] == 2
    else:
        assert respuesta.status_code == 409, respuesta.json()
        assert respuesta.json()["error"]["code"] == (
            "INVALID_STATE" if identico else "IDEMPOTENCY_CONFLICT"
        )
    if cambio == "revocacion":
        assert anteriores[0]["auto_activation"] is False
        assert client.get(ACTIVE_URL).json()["data"]["context_id"] is None
    assert client.get(URL).json()["data"] == anteriores
    assert revision(user_id) == previa


@pytest.mark.parametrize("primero", [URL, EVENTS_URL])
def test_uuid_nuevo_no_se_comparte_entre_operaciones_del_mismo_usuario(client, user_id, primero):
    datos = body()
    seleccion = event(event_id=datos["operation_id"], occurred_at=ANTES)
    solicitudes = {URL: datos, EVENTS_URL: seleccion}
    segundo = EVENTS_URL if primero == URL else URL
    original = client.post(primero, json=solicitudes[primero])
    assert original.status_code == (201 if primero == URL else 200)
    previa = revision(user_id)
    rechazo = client.post(segundo, json=solicitudes[segundo])
    assert rechazo.status_code == 409
    assert rechazo.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    otro = client_for(create_user())
    assert otro.post(segundo, json=solicitudes[segundo]).status_code == (201 if segundo == URL else 200)
    esperado = original.json()["data"]
    if primero == EVENTS_URL:
        esperado["status"] = "DUPLICATE"
    assert client.post(primero, json=solicitudes[primero]).json() == {"data": esperado}
    assert revision(user_id) == previa


@pytest.mark.parametrize("estado", ["original", "editado", "eliminado"])
def test_migracion_preserva_uuid_compartido_en_0003(base_0003, estado):
    config, motor = base_0003
    usuario, contexto, identificador = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    datos = body(operation_id=str(identificador), **AUTO)
    seleccion = event(event_id=str(identificador), context_id=str(contexto), occurred_at=ANTES)
    with motor.begin() as conexion:
        parametros = {
            "u": usuario, "c": contexto, "id": identificador, "fecha": ANTES, "recepcion": AHORA,
        }
        for sql in (
            "INSERT INTO usuario (usuario_id, email, password_hash) VALUES (:u, 'a@example.com', 'x')",
            """INSERT INTO contexto (contexto_id, usuario_id, nombre, icono, activacion_automatica)
               VALUES (:c, :u, 'Casa', 'home', true)""",
            "INSERT INTO ubicacion VALUES (:c, 1, 2, 10)",
            "INSERT INTO contexto_tipo_actividad VALUES (:c, 'ESTIRAMIENTO')",
            """INSERT INTO operacion_idempotente (usuario_id, operacion_id, tipo_operacion, recurso_id)
               VALUES (:u, :id, 'CONTEXT_CREATE', :c)""",
            """INSERT INTO contexto_activo (usuario_id, contexto_id, origen, evento_id,
                                            fecha_ocurrencia, fecha_recepcion)
               VALUES (:u, :c, 'MANUAL', :id, :fecha, :recepcion)""",
        ):
            conexion.execute(text(sql), parametros)
        otro = conexion.scalar(text("""
            INSERT INTO usuario (usuario_id, email, password_hash)
            VALUES (gen_random_uuid(), 'b@example.com', 'x') RETURNING usuario_id
        """))
        if estado == "editado":
            conexion.execute(text("UPDATE contexto SET nombre = 'Otro'"))
        elif estado == "eliminado":
            conexion.execute(text("DELETE FROM contexto"))

    command.upgrade(config, "head")
    ajeno = client_for(otro)
    create(ajeno, operation_id=str(identificador))
    rechazo = ajeno.post(EVENTS_URL, json=seleccion)
    assert rechazo.status_code == 409
    assert rechazo.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    cliente = client_for(usuario)
    respuesta = cliente.post(EVENTS_URL, json=seleccion)
    if estado == "eliminado":
        assert respuesta.status_code == 409
        assert respuesta.json()["error"]["code"] == "INVALID_STATE"
    else:
        assert respuesta.status_code == 200, respuesta.json()
        acuse = respuesta.json()["data"]
        assert acuse["status"] == "DUPLICATE"
        assert acuse["event_id"] == str(identificador)
        assert acuse["received_at"] == AHORA
        incompatible = cliente.post(EVENTS_URL, json=seleccion | {"occurred_at": AHORA})
        assert incompatible.status_code == 409
        assert incompatible.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
        activar(cliente, {"id": str(contexto)}, source="MANUAL", occurred_at=DESPUES)
        assert cliente.post(EVENTS_URL, json=seleccion).json()["data"] == acuse
        assert cliente.get(ACTIVE_URL).json()["data"]["occurred_at"] == DESPUES

    creacion = cliente.post(URL, json=datos)
    if estado == "original":
        assert creacion.status_code == 200
        assert creacion.json()["data"]["id"] == str(contexto)
        assert creacion.json()["data"]["auto_activation"] is False
        assert creacion.json()["data"]["version"] == 2
    else:
        assert creacion.status_code == 409
        assert creacion.json()["error"]["code"] == "INVALID_STATE"
    if estado == "editado":
        actual = datos | {"name": "Otro", "auto_activation": False}
        assert cliente.post(URL, json=actual).json()["error"]["code"] == "INVALID_STATE"
    with motor.connect() as conexion:
        assert conexion.execute(text("""
            SELECT fecha_recepcion, huella IS NOT NULL FROM acuse_contexto_0003
            WHERE usuario_id = :u AND operacion_id = :id
        """), parametros).one() == (datetime.fromisoformat(AHORA), estado != "eliminado")
        assert conexion.execute(text("""
            SELECT tipo_operacion, recurso_id, huella IS NOT NULL FROM operacion_idempotente
            WHERE usuario_id = :u AND operacion_id = :id
        """), parametros).one() == ("CONTEXT_CREATE", contexto, estado == "original")
