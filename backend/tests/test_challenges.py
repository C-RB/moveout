import base64
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.modules.accounts.application import profile_service as modulo_perfil
from app.modules.gamification.application import challenge_service as modulo_desafios
from app.modules.gamification.domain.challenges import seleccionar_codigo_desafio
from app.shared.database import engine
from app.shared.logical_day import dia_logico_de_fecha
from conftest import client_for, create_exercise, create_user, run

URL = "/api/v1/gamification/challenges"

AHORA = datetime(2026, 10, 15, 12, 0, tzinfo=UTC)
LUNES = date(2026, 10, 5)
APP = "com.app.ejemplo"


def scalar(statement: str, **valores):
    with engine.connect() as conexion:
        return conexion.execute(text(statement), valores).scalar_one()


def configurar(
    usuario,
    *,
    zona: str = "UTC",
    reinicio: str = "00:00",
    apps: tuple[str, ...] = (APP,),
    base: int = 60,
    fecha: str = "2026-01-01T00:00:00Z",
):
    run(
        """INSERT INTO configuracion (usuario_id, zona_horaria, fecha_actualizacion)
           VALUES (:u, :z, :f)""",
        u=usuario, z=zona, f=fecha,
    )
    run("INSERT INTO version_configuracion_usuario (usuario_id) VALUES (:u)", u=usuario)
    run(
        """INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, fecha_actualizacion)
           VALUES (:u, :b, :r, true, 2, :f)""",
        u=usuario, b=base, r=reinicio, f=fecha,
    )
    for app in apps:
        run(
            "INSERT INTO limite_diario_app (usuario_id, paquete_app) VALUES (:u, :a)",
            u=usuario, a=app,
        )


def insertar_asignacion(usuario, semana: date, codigo: str, *, avance=0, completado=False):
    identificador = uuid.uuid4()
    run(
        """INSERT INTO desafio_semanal (desafio_semanal_id, usuario_id, codigo_desafio,
               semana_inicio, avance_actual, completado, fecha_completado)
           VALUES (:id, :u, :c, :s, :a, :ok,
                   CASE WHEN :ok THEN '2026-10-09T00:00:00Z'::timestamptz END)""",
        id=identificador, u=usuario, c=codigo, s=semana, a=avance, ok=completado,
    )
    return identificador


def crear_intervencion(
    usuario,
    ocurrida: datetime,
    *,
    aplazamientos: int = 0,
    estado: str = "PENDING",
):
    evento_id, intervencion_id = uuid.uuid4(), uuid.uuid4()
    fin = ocurrida
    inicio = fin - timedelta(seconds=30)
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion,
               fin_sesion, fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :u, :app, :inicio, :fin, :fin, 30, 1, 1)""",
        id=evento_id, u=usuario, app=APP, inicio=inicio, fin=fin,
    )
    run(
        """INSERT INTO intervencion (intervencion_id, usuario_id, evento_uso_id,
               por_limite_diario, nivel_solicitado, nivel_aplicado, estado_intervencion,
               aplazamientos, fecha_creacion)
           VALUES (:id, :u, :evento, true, 'SUAVE', 'SUAVE', :estado, :apl, :fin)""",
        id=intervencion_id, u=usuario, evento=evento_id, estado=estado,
        apl=aplazamientos, fin=fin,
    )
    return intervencion_id


def crear_postpone(usuario, intervencion: uuid.UUID, ocurrida: datetime):
    evento_id = uuid.uuid4()
    run(
        """INSERT INTO operacion_idempotente (usuario_id, operacion_id, tipo_operacion, recurso_id)
           VALUES (:u, :e, 'INTERVENTION_EVENT', :i)""",
        u=usuario, e=evento_id, i=intervencion,
    )
    run(
        """INSERT INTO evento_intervencion (usuario_id, evento_id, intervencion_id,
               fecha_ocurrencia, accion)
           VALUES (:u, :e, :i, :f, 'POSTPONE')""",
        u=usuario, e=evento_id, i=intervencion, f=ocurrida,
    )


def crear_giro(
    intervencion: uuid.UUID,
    ocurrida: datetime,
    *,
    tipo_pausa: str = "ESTIRAMIENTO_RAPIDO",
    aceptado: bool = True,
    descartado: bool = False,
    resultado: str = "ACTIVITY",
):
    giro_id = uuid.uuid4()
    run(
        """INSERT INTO giro_ruleta (giro_ruleta_id, intervencion_id, numero_giro,
               multiplicador, tipo_resultado, tipo_pausa, minutos_premio,
               fecha_ocurrencia, fecha_validacion, aceptado, descartado)
           VALUES (:id, :i, 1, 1, :resultado, :tipo, NULL, :f, :f, :aceptado, :descartado)""",
        id=giro_id, i=intervencion, resultado=resultado, tipo=tipo_pausa,
        f=ocurrida, aceptado=aceptado, descartado=descartado,
    )
    return giro_id


def crear_pausa(
    usuario,
    ejercicio_id,
    ocurrida: datetime,
    *,
    intervencion: uuid.UUID | None = None,
    giro: uuid.UUID | None = None,
    tipo: str = "ESTIRAMIENTO_RAPIDO",
    origen: str | None = None,
    desenlace: str = "COMPLETED",
    actividad: bool | None = None,
):
    pausa_id, resultado_id = uuid.uuid4(), uuid.uuid4()
    origen = origen or ("INTERVENTION" if intervencion else "MANUAL")
    actividad = (desenlace == "COMPLETED") if actividad is None else actividad
    run(
        """INSERT INTO pausa (pausa_id, usuario_id, pausa_local_id, ejercicio_id,
               intervencion_id, giro_ruleta_id, origen, tipo_pausa, metodo_verificacion,
               version_configuracion, estado_pausa, fecha_inicio, series_efectivas,
               repeticiones_efectivas, segundos_activos_efectivos, segundos_descanso_efectivos,
               duracion_estimada_segundos)
           VALUES (:id, :u, :local, :ejercicio, :intervencion, :giro, :origen, :tipo,
                   'MANUAL', 1, :estado, :inicio, 1, 5, NULL, 0, 20)""",
        id=pausa_id, u=usuario, local=uuid.uuid4(), ejercicio=ejercicio_id,
        intervencion=intervencion, giro=giro, origen=origen, tipo=tipo,
        estado="COMPLETED" if desenlace == "COMPLETED" else "STARTED",
        inicio=ocurrida - timedelta(seconds=20),
    )
    run(
        """INSERT INTO resultado_pausa (resultado_pausa_id, pausa_id, metodo,
               desenlace_pausa, repeticiones_contadas, series_completadas, segundos_activos,
               actividad_cumplida, fecha_ocurrencia, fecha_recepcion)
           VALUES (:id, :pausa, 'MANUAL', :desenlace, :reps, :series, :segundos, :actividad,
                   :fecha, '2026-12-01T00:00:00Z')""",
        id=resultado_id, pausa=pausa_id, desenlace=desenlace,
        reps=5 if actividad else 0, series=1 if actividad else 0,
        segundos=20 if actividad else 0, actividad=actividad, fecha=ocurrida,
    )
    return pausa_id, resultado_id


def crear_cobertura(usuario, dia: date, *, apps=(APP,), estado="AVAILABLE"):
    inicio = datetime.combine(dia, time(0, 0), tzinfo=UTC)
    fin = inicio + timedelta(days=1)
    for app_package in apps:
        run(
            """INSERT INTO evento_cobertura (evento_cobertura_id, usuario_id, paquete_app,
                   inicio_intervalo, fin_intervalo, estado_monitoreo, version_configuracion,
                   fecha_ocurrencia, fecha_recepcion)
               VALUES (gen_random_uuid(), :u, :app, :inicio, :fin, :estado, 1, :fin, :fin)""",
            u=usuario, app=app_package, inicio=inicio, fin=fin, estado=estado,
        )


def crear_uso(usuario, inicio: datetime, segundos: int, *, app=APP):
    fin = inicio + timedelta(seconds=segundos)
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion,
               fin_sesion, fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (gen_random_uuid(), :u, :app, :inicio, :fin, :fin, :segundos, 1, 1)""",
        u=usuario, app=app, inicio=inicio, fin=fin, segundos=segundos,
    )


def consultar(client, **params):
    respuesta = client.get(URL, params=params)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def fijar_reloj(monkeypatch, ahora: datetime):
    monkeypatch.setattr(modulo_desafios, "utc_now", lambda: ahora)


@pytest.fixture
def ejercicio_id():
    return create_exercise("Ejercicio de desafíos")


# --- Autenticación, validación y filtros ---

def test_exige_autenticacion_y_sesion_activa(client, user_id):
    configurar(user_id)
    assert TestClient(app).get(URL).status_code == 401
    assert TestClient(app, headers={"Authorization": "Bearer invalido"}).get(URL).status_code == 401
    run("UPDATE sesion SET fecha_revocacion = now() WHERE usuario_id = :u", u=user_id)
    respuesta = client.get(URL)
    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["code"] == "UNAUTHENTICATED"


@pytest.mark.parametrize("params", [
    {"week_start": "2026-10-06"},
    {"week_start": "2026-02-30"},
    {"week_start": "05-10-2026"},
    {"extra": "1"},
    {"limit": 0},
    {"limit": 101},
    {"limit": "1.5"},
    {"limit": "abc"},
])
def test_valida_parametros_con_422(client, user_id, params):
    configurar(user_id)
    respuesta = client.get(URL, params=params)
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"


def test_rechaza_parametros_duplicados_y_no_lunes_con_issue(client, user_id):
    configurar(user_id)
    duplicado = client.get(URL + "?limit=10&limit=20")
    assert duplicado.status_code == 422
    assert any(d["issue"] == "duplicate" for d in duplicado.json()["error"]["details"])

    no_lunes = client.get(URL, params={"week_start": "2026-10-06"})
    assert no_lunes.status_code == 422
    assert no_lunes.json()["error"]["details"] == [
        {"field": "week_start", "issue": "not_monday"}
    ]


def test_cursor_invalido_ajeno_y_fuera_del_conjunto(client, user_id):
    configurar(user_id)
    insertar_asignacion(user_id, LUNES, "SIN_APLAZAR")
    assert client.get(URL, params={"cursor": "no-es-cursor"}).status_code == 400
    assert client.get(URL, params={"week_start": "2026-10-05", "cursor": "x"}).status_code == 400

    cursor = consultar(client, week_start="2026-10-05")["pagination"]
    assert cursor == {"next_cursor": None, "has_more": False}

    # Cursor de otra persona con la misma estructura.
    ajeno = create_user()
    configurar(ajeno)
    insertar_asignacion(ajeno, LUNES, "SIN_APLAZAR")
    id_ajeno = scalar(
        "SELECT desafio_semanal_id FROM desafio_semanal WHERE usuario_id = :u", u=ajeno,
    )
    etiqueta = "week:2026-10-05"
    cursor_ajeno = base64.urlsafe_b64encode(
        json.dumps([etiqueta, str(id_ajeno)]).encode()
    ).decode()
    assert client.get(URL, params={"week_start": "2026-10-05", "cursor": cursor_ajeno}).status_code == 400

    # Cursor válido de historial usado con filtro semanal incompatible.
    otro_lunes = date(2026, 9, 28)
    insertar_asignacion(user_id, otro_lunes, "HIDRA_SCROLL")
    historial = consultar(client, limit=1)
    cursor_historial = historial["pagination"]["next_cursor"]
    if cursor_historial is not None:
        r = client.get(URL, params={"week_start": "2026-10-05", "cursor": cursor_historial})
        assert r.status_code == 400
    # Posición existente pero de otra semana para el filtro.
    id_otra = scalar(
        "SELECT desafio_semanal_id FROM desafio_semanal WHERE usuario_id = :u AND semana_inicio = :s",
        u=user_id, s=otro_lunes,
    )
    cursor_fuera = base64.urlsafe_b64encode(
        json.dumps([etiqueta, str(id_otra)]).encode()
    ).decode()
    assert client.get(URL, params={"week_start": "2026-10-05", "cursor": cursor_fuera}).status_code == 400


def test_filtro_sin_asignacion_pasada_devuelve_lista_vacia_y_no_crea(client, user_id):
    configurar(user_id)
    respuesta = consultar(client, week_start="2026-10-05")
    assert respuesta == {"data": [], "pagination": {"next_cursor": None, "has_more": False}}
    assert scalar("SELECT count(*) FROM desafio_semanal") == 0
    assert scalar("SELECT count(*) FROM racha_usuario") == 0
    assert scalar("SELECT count(*) FROM recompensa") == 0


# --- Materialización, persistencia, selección, paginación y concurrencia ---

def test_materializa_semana_actual_con_id_estable_y_sin_repetir_la_anterior(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    semana_actual = date(2026, 10, 12)
    anterior = date(2026, 10, 5)
    codigo_anterior = "HIDRA_SCROLL"
    insertar_asignacion(user_id, anterior, codigo_anterior)

    primera = consultar(client)
    assert len(primera["data"]) == 2
    actual = primera["data"][0]
    assert actual["code"] != codigo_anterior
    assert actual["name"] and actual["condition"] and actual["progress"]["target"] > 0
    assert actual["period"] == {
        "from": "2026-10-12T00:00:00Z",
        "to": "2026-10-19T00:00:00Z",
        "time_zone": "UTC",
    }
    assert set(actual) == {
        "id", "code", "name", "condition", "period", "progress", "completed", "completed_at",
    }
    assert set(actual["progress"]) == {"current", "target", "details"}
    assert "xp" not in json.dumps(actual)

    segunda = consultar(client)
    assert segunda["data"][0]["id"] == actual["id"]
    assert segunda["data"][0]["code"] == actual["code"]
    assert scalar("SELECT count(*) FROM desafio_semanal WHERE semana_inicio = :s", s=semana_actual) == 1

    # La selección coincide con SHA-256 sobre usuario y lunes cuando no hay anterior inmediato.
    otro = create_user()
    configurar(otro)
    resultado_otro = consultar(client_for(otro))
    codigo_esperado = seleccionar_codigo_desafio(otro, semana_actual, [
        __import__("app.modules.gamification.domain.challenges", fromlist=["CATALOGO_CANONICO"]).CATALOGO_CANONICO
    ][0])
    assert resultado_otro["data"][0]["code"] == codigo_esperado


def test_pagina_historial_de_mas_reciente_a_mas_antigua_con_cursor(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch, datetime(2026, 10, 15, 12, 0, tzinfo=UTC))
    for semana, codigo in [
        (date(2026, 10, 12), "SIN_APLAZAR"),
        (date(2026, 10, 5), "HIDRA_SCROLL"),
        (date(2026, 9, 28), "SEMANA_EN_MOVIMIENTO"),
        (date(2026, 9, 21), "VARIEDAD_EN_MOVIMIENTO"),
    ]:
        insertar_asignacion(user_id, semana, codigo)

    primera = consultar(client, limit=2)
    assert [item["code"] for item in primera["data"]] == ["SIN_APLAZAR", "HIDRA_SCROLL"]
    assert primera["pagination"]["has_more"] is True
    cursor = primera["pagination"]["next_cursor"]
    assert cursor and "SIN_APLAZAR" not in base64.urlsafe_b64decode(cursor).decode()

    segunda = consultar(client, limit=2, cursor=cursor)
    assert [item["code"] for item in segunda["data"]] == ["SEMANA_EN_MOVIMIENTO", "VARIEDAD_EN_MOVIMIENTO"]
    assert segunda["pagination"] == {"next_cursor": None, "has_more": False}
    assert {item["id"] for item in primera["data"]}.isdisjoint(
        {item["id"] for item in segunda["data"]}
    )


def test_concurrencia_misma_asignacion_y_sin_efectos_en_recompensas_ni_rachas(monkeypatch, user_id, ejercicio_id):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    semana_actual = date(2026, 10, 12)
    run(
        "INSERT INTO racha_usuario (usuario_id, racha_actual, mejor_racha) VALUES (:u, 4, 7)",
        u=user_id,
    )
    barrera = Barrier(2, timeout=10)

    def consultar_paralelo():
        cliente = client_for(user_id)
        barrera.wait()
        return cliente.get(URL)

    with ThreadPoolExecutor(max_workers=2) as grupo:
        respuestas = list(grupo.map(lambda _: consultar_paralelo(), range(2)))
    assert all(r.status_code == 200 for r in respuestas), [r.text for r in respuestas]
    datos = [r.json()["data"][0] for r in respuestas]
    assert datos[0]["id"] == datos[1]["id"]
    assert datos[0]["code"] == datos[1]["code"]
    assert scalar("SELECT count(*) FROM desafio_semanal WHERE semana_inicio = :s", s=semana_actual) == 1
    assert scalar("SELECT count(*) FROM recompensa") == 0
    assert scalar("SELECT count(*) FROM decision_recompensa") == 0
    assert scalar("SELECT racha_actual FROM racha_usuario WHERE usuario_id = :u", u=user_id) == 4
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0


def test_aislamiento_entre_propietarios(client, user_id):
    configurar(user_id)
    insertar_asignacion(user_id, LUNES, "SIN_APLAZAR")
    otro = create_user()
    configurar(otro)
    insertar_asignacion(otro, LUNES, "HIDRA_SCROLL")

    propio = consultar(client, week_start="2026-10-05")
    ajeno = consultar(client_for(otro), week_start="2026-10-05")
    assert [x["code"] for x in propio["data"]] == ["SIN_APLAZAR"]
    assert [x["code"] for x in ajeno["data"]] == ["HIDRA_SCROLL"]


# --- Reglas de negocio por el endpoint ---

def test_hidra_scroll_cuenta_un_impulso_por_intervencion_en_tres_franjas(
    monkeypatch, client, user_id, ejercicio_id,
):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    insertar_asignacion(user_id, LUNES, "HIDRA_SCROLL")
    i1 = crear_intervencion(user_id, datetime(2026, 10, 5, 10, tzinfo=UTC))
    i2 = crear_intervencion(user_id, datetime(2026, 10, 6, 14, tzinfo=UTC))
    i3 = crear_intervencion(user_id, datetime(2026, 10, 7, 20, tzinfo=UTC))
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 5, 10, 5, tzinfo=UTC), intervencion=i1)
    # Segunda pausa de la misma intervención: no aporta otro impulso.
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 5, 20, tzinfo=UTC), intervencion=i1)
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 6, 14, 5, tzinfo=UTC), intervencion=i2)
    manual = crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 6, 21, tzinfo=UTC))

    parcial = consultar(client, week_start="2026-10-05")["data"][0]
    assert parcial["progress"]["current"] == 2
    assert parcial["completed"] is False and parcial["completed_at"] is None
    assert parcial["progress"]["details"]["noche"] is False

    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 7, 20, 5, tzinfo=UTC), intervencion=i3)
    completa = consultar(client, week_start="2026-10-05")["data"][0]
    assert completa["progress"]["current"] == 3
    assert completa["completed"] is True
    assert completa["completed_at"] == "2026-10-07T20:05:00Z"
    assert completa["progress"]["details"] == {
        "manana": True, "tarde": True, "noche": True, "historial_incompleto": False,
    }
    assert scalar(
        "SELECT avance_actual FROM desafio_semanal WHERE semana_inicio = :s", s=LUNES,
    ) == 3
    assert scalar(
        "SELECT fecha_completado FROM desafio_semanal WHERE semana_inicio = :s", s=LUNES,
    ) == datetime(2026, 10, 7, 20, 5, tzinfo=UTC)
    assert manual


def test_semana_en_movimiento_exige_cinco_pausas_y_tres_dias(
    monkeypatch, client, user_id, ejercicio_id,
):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    insertar_asignacion(user_id, LUNES, "SEMANA_EN_MOVIMIENTO")
    i1 = crear_intervencion(user_id, datetime(2026, 10, 5, 10, tzinfo=UTC))
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 5, 10, tzinfo=UTC), intervencion=i1)
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 5, 11, tzinfo=UTC))
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 5, 12, tzinfo=UTC))
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 6, 10, tzinfo=UTC))
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 7, 10, tzinfo=UTC))
    # Una pausa abandonada no cuenta.
    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 8, 10, tzinfo=UTC),
        desenlace="ABANDONED", actividad=False,
    )
    datos = consultar(client, week_start="2026-10-05")["data"][0]
    assert datos["progress"]["current"] == 5
    assert datos["progress"]["details"]["pausas_completadas"] == 5
    assert datos["progress"]["details"]["dias_distintos"] == 3
    assert datos["completed"] is True
    assert datos["completed_at"] == "2026-10-07T10:00:00Z"


def test_sin_aplazar_excluye_contador_y_evento_postpone(monkeypatch, client, user_id, ejercicio_id):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    insertar_asignacion(user_id, LUNES, "SIN_APLAZAR")
    valida1 = crear_intervencion(user_id, datetime(2026, 10, 5, 10, tzinfo=UTC))
    valida2 = crear_intervencion(user_id, datetime(2026, 10, 5, 11, tzinfo=UTC))
    valida3 = crear_intervencion(user_id, datetime(2026, 10, 5, 12, tzinfo=UTC))
    por_contador = crear_intervencion(user_id, datetime(2026, 10, 5, 13, tzinfo=UTC), aplazamientos=1)
    por_evento = crear_intervencion(user_id, datetime(2026, 10, 5, 14, tzinfo=UTC))
    crear_postpone(user_id, por_evento, datetime(2026, 10, 5, 14, 1, tzinfo=UTC))

    for indice, intervencion in enumerate((valida1, valida2, valida3, por_contador, por_evento)):
        crear_pausa(
            user_id, ejercicio_id,
            datetime(2026, 10, 5, 15 + indice, tzinfo=UTC),
            intervencion=intervencion,
        )
    datos = consultar(client, week_start="2026-10-05")["data"][0]
    assert datos["progress"]["current"] == 3
    assert datos["progress"]["details"]["pausas_validas"] == 3
    assert datos["completed"] is True


def test_variedad_solo_acredita_giros_activity_aceptados_coherentes(
    monkeypatch, client, user_id, ejercicio_id,
):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    insertar_asignacion(user_id, LUNES, "VARIEDAD_EN_MOVIMIENTO")
    for indice, tipo in enumerate(("ESTIRAMIENTO_RAPIDO", "RESET_POSTURA", "PAUSA_OCULAR")):
        intervencion = crear_intervencion(
            user_id, datetime(2026, 10, 5, 10 + indice, tzinfo=UTC), estado="PAUSE_ACCEPTED",
        )
        giro = crear_giro(intervencion, datetime(2026, 10, 5, 10 + indice, tzinfo=UTC), tipo_pausa=tipo)
        crear_pausa(
            user_id, ejercicio_id,
            datetime(2026, 10, 5, 11 + indice, tzinfo=UTC),
            intervencion=intervencion, giro=giro, tipo=tipo,
        )
    # Pausa manual, giro no aceptado y tipo incoherente no suman tipos.
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 5, 20, tzinfo=UTC), tipo="BAJO_IMPACTO")
    intervencion_descartada = crear_intervencion(
        user_id, datetime(2026, 10, 5, 21, tzinfo=UTC), estado="PAUSE_ACCEPTED",
    )
    giro_descartado = crear_giro(
        intervencion_descartada, datetime(2026, 10, 5, 21, tzinfo=UTC),
        tipo_pausa="BAJO_IMPACTO", aceptado=False, descartado=True,
    )
    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 5, 21, 5, tzinfo=UTC),
        intervencion=intervencion_descartada, giro=giro_descartado, tipo="BAJO_IMPACTO",
    )
    intervencion_incoherente = crear_intervencion(
        user_id, datetime(2026, 10, 5, 22, tzinfo=UTC), estado="PAUSE_ACCEPTED",
    )
    giro_incoherente = crear_giro(
        intervencion_incoherente, datetime(2026, 10, 5, 22, tzinfo=UTC),
        tipo_pausa="EJERCICIOS_CORTOS",
    )
    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 5, 22, 5, tzinfo=UTC),
        intervencion=intervencion_incoherente, giro=giro_incoherente, tipo="BAJO_IMPACTO",
    )

    datos = consultar(client, week_start="2026-10-05")["data"][0]
    assert datos["progress"]["current"] == 3
    assert datos["progress"]["details"]["tipos"] == [
        "ESTIRAMIENTO_RAPIDO", "PAUSA_OCULAR", "RESET_POSTURA",
    ]
    assert datos["completed"] is True


def test_objetivo_consciente_completa_al_cerrar_el_cuarto_dia_acreditado(
    monkeypatch, client, user_id,
):
    configurar(user_id, base=60)
    fijar_reloj(monkeypatch, datetime(2026, 10, 15, 12, tzinfo=UTC))
    insertar_asignacion(user_id, LUNES, "OBJETIVO_CONSCIENTE")
    for offset in range(7):
        crear_cobertura(user_id, LUNES + timedelta(days=offset))

    datos = consultar(client, week_start="2026-10-05")["data"][0]
    assert datos["progress"]["current"] == 4
    assert datos["progress"]["details"]["dias_cumplidos"] == 7
    assert datos["progress"]["details"]["historial_incompleto"] is False
    assert datos["completed"] is True
    # El cuarto día lógico (8 de octubre) cierra al comenzar el 9.
    assert datos["completed_at"] == "2026-10-09T00:00:00Z"


def test_objetivo_consciente_con_caida_y_evidencia_insuficiente_conserva_avance(
    monkeypatch, client, user_id, ejercicio_id,
):
    configurar(user_id, base=60)
    fijar_reloj(monkeypatch, datetime(2026, 10, 15, 12, tzinfo=UTC))
    insertar_asignacion(user_id, LUNES, "OBJETIVO_CONSCIENTE")
    for offset in range(3):
        crear_cobertura(user_id, LUNES + timedelta(days=offset))
    # Los días 8 a 11 quedan sin cobertura: insuficientes, no se acreditan.
    datos = consultar(client, week_start="2026-10-05")["data"][0]
    assert datos["progress"]["current"] == 3
    assert datos["completed"] is False
    assert datos["progress"]["details"]["historial_incompleto"] is True
    assert "2026-10-08" in datos["progress"]["details"]["dias_sin_acreditar"]

    # Día 8 con cobertura completa pero uso sobre el límite: incumplido, no insuficiente.
    crear_cobertura(user_id, date(2026, 10, 8))
    crear_uso(user_id, datetime(2026, 10, 8, 10, tzinfo=UTC), 3601)
    datos = consultar(client, week_start="2026-10-05")["data"][0]
    assert "2026-10-08" not in datos["progress"]["details"]["dias_sin_acreditar"]
    assert datos["progress"]["current"] == 3
    assert datos["progress"]["details"]["historial_incompleto"] is True

    # Ajustar el uso al límite y completar una pausa propuesta acredita el cuarto día.
    run(
        "UPDATE evento_uso SET segundos_uso = 3600 WHERE usuario_id = :u", u=user_id,
    )
    intervencion = crear_intervencion(user_id, datetime(2026, 10, 8, 11, tzinfo=UTC))
    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 8, 11, 5, tzinfo=UTC), intervencion=intervencion,
    )
    datos = consultar(client, week_start="2026-10-05")["data"][0]
    assert datos["progress"]["current"] == 4
    assert datos["completed"] is True
    assert datos["completed_at"] == "2026-10-09T00:00:00Z"
    assert datos["progress"]["details"]["historial_incompleto"] is True


def test_evento_tardio_se_atribuye_a_la_semana_original(monkeypatch, client, user_id, ejercicio_id):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    insertar_asignacion(user_id, LUNES, "SEMANA_EN_MOVIMIENTO")
    # Resultado con ocurrencia original del viernes 9 cerca de medianoche; recepción muy posterior.
    crear_pausa(user_id, ejercicio_id, datetime(2026, 10, 9, 23, 59, tzinfo=UTC))
    datos = consultar(client, week_start="2026-10-05")["data"][0]
    assert datos["progress"]["current"] == 1

    # El mismo evento no altera la semana siguiente.
    insertar_asignacion(user_id, date(2026, 10, 12), "SEMANA_EN_MOVIMIENTO")
    otra = consultar(client, week_start="2026-10-12")["data"][0]
    assert otra["progress"]["current"] == 0


# --- Fronteras semanales, DST y degradación histórica ---

def test_fronteras_semanales_respetan_zona_reinicio_y_dst(monkeypatch, client, user_id):
    configurar(user_id, zona="America/Santiago", reinicio="00:00")
    fijar_reloj(monkeypatch, datetime(2026, 10, 15, 12, tzinfo=UTC))
    # Semana que incluye el cambio de horario de primavera chileno (6 sep 2026).
    lunes = date(2026, 8, 31)
    insertar_asignacion(user_id, lunes, "SEMANA_EN_MOVIMIENTO")
    datos = consultar(client, week_start=lunes.isoformat())["data"][0]
    inicio = dia_logico_de_fecha(lunes, "America/Santiago", time(0, 0))
    fin = dia_logico_de_fecha(date(2026, 9, 7), "America/Santiago", time(0, 0))
    assert datos["period"]["from"] == inicio.starts_at.isoformat().replace("+00:00", "Z")
    assert datos["period"]["to"] == fin.starts_at.isoformat().replace("+00:00", "Z")
    assert datos["period"]["time_zone"] == "America/Santiago"
    assert (fin.starts_at - inicio.starts_at) == timedelta(hours=167)


def test_periodo_no_verificable_responde_500_internal_error(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    insertar_asignacion(user_id, LUNES, "SEMANA_EN_MOVIMIENTO")
    # La configuración actual dice haber cambiado después del periodo sin evidencia anterior.
    run(
        """UPDATE configuracion SET version_registro = 3,
               zona_vigente_desde = '2026-10-10T00:00:00Z' WHERE usuario_id = :u""",
        u=user_id,
    )
    respuesta = client.get(URL, params={"week_start": "2026-10-05"})
    assert respuesta.status_code == 500
    assert respuesta.json()["error"]["code"] == "INTERNAL_ERROR"
    # No se inventa progreso ni se borra la asignación.
    assert scalar("SELECT count(*) FROM desafio_semanal WHERE semana_inicio = :s", s=LUNES) == 1


# --- Congruencia con GET/PATCH /me y solo lectura ---

def test_perfil_comparte_evaluador_sin_escribir_asignacion_ni_progreso(monkeypatch, user_id, ejercicio_id):
    configurar(user_id)
    ahora = datetime(2026, 10, 15, 12, tzinfo=UTC)
    semana = date(2026, 10, 12)

    class RelojFijo(datetime):
        @classmethod
        def now(cls, tz=None):
            return ahora if tz is not None else ahora.replace(tzinfo=None)

    monkeypatch.setattr(modulo_perfil, "datetime", RelojFijo)
    monkeypatch.setattr(modulo_desafios, "utc_now", lambda: ahora)

    cliente = client_for(user_id)
    # Sin asignación, el perfil no materializa nada.
    assert cliente.get("/api/v1/me").json()["data"]["gamification"]["challenge_completed"] is False
    assert scalar("SELECT count(*) FROM desafio_semanal") == 0

    asignacion = insertar_asignacion(user_id, semana, "SEMANA_EN_MOVIMIENTO")
    intervencion = crear_intervencion(user_id, datetime(2026, 10, 12, 10, tzinfo=UTC))
    for indice, dia in enumerate((12, 13, 14, 14, 14)):
        crear_pausa(
            user_id, ejercicio_id,
            datetime(2026, 10, dia, 11 + indice, tzinfo=UTC),
            intervencion=intervencion,
        )
    # El perfil evalúa en solo lectura aunque el avance persistido siga en cero.
    perfil = cliente.get("/api/v1/me")
    assert perfil.status_code == 200
    assert perfil.json()["data"]["gamification"]["challenge_completed"] is True
    assert scalar(
        "SELECT avance_actual FROM desafio_semanal WHERE desafio_semanal_id = :id",
        id=asignacion,
    ) == 0
    assert scalar("SELECT completado FROM desafio_semanal WHERE desafio_semanal_id = :id", id=asignacion) is False
    assert scalar("SELECT count(*) FROM recompensa") == 0
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0

    patch = cliente.patch("/api/v1/me", headers={"If-Match": '"1"'}, json={"name": "Belén"})
    assert patch.status_code == 200
    assert patch.json()["data"]["gamification"]["challenge_completed"] is True
    assert scalar(
        "SELECT avance_actual FROM desafio_semanal WHERE desafio_semanal_id = :id",
        id=asignacion,
    ) == 0

    # GET #45 sí persiste el avance y el perfil sigue coincidiendo.
    datos = cliente.get(URL, params={"week_start": semana.isoformat()}).json()["data"][0]
    assert datos["completed"] is True
    assert scalar(
        "SELECT avance_actual FROM desafio_semanal WHERE desafio_semanal_id = :id",
        id=asignacion,
    ) == 5
    assert cliente.get("/api/v1/me").json()["data"]["gamification"]["challenge_completed"] is True


def test_perfil_conserva_cumplimiento_acreditado_si_falta_evidencia_historica(monkeypatch, user_id):
    configurar(user_id)
    ahora = datetime(2026, 10, 15, 12, tzinfo=UTC)
    semana = date(2026, 10, 12)

    class RelojFijo(datetime):
        @classmethod
        def now(cls, tz=None):
            return ahora if tz is not None else ahora.replace(tzinfo=None)

    monkeypatch.setattr(modulo_perfil, "datetime", RelojFijo)
    # Asignación ya acreditada en una semana cuyo periodo ya no es verificable.
    insertar_asignacion(
        user_id, semana, "OBJETIVO_CONSCIENTE", avance=4, completado=True,
    )
    run(
        """UPDATE configuracion SET version_registro = 3,
               zona_vigente_desde = '2026-10-14T00:00:00Z' WHERE usuario_id = :u""",
        u=user_id,
    )
    cliente = client_for(user_id)
    assert cliente.get("/api/v1/me").json()["data"]["gamification"]["challenge_completed"] is True


def test_correccion_tardia_revoca_cuatro_dias_objetivo_y_perfil_lee_antes_de_persistir(
    monkeypatch, user_id,
):
    configurar(user_id, base=60)
    ahora = datetime(2026, 10, 18, 12, tzinfo=UTC)
    semana = date(2026, 10, 12)

    class RelojFijo(datetime):
        @classmethod
        def now(cls, tz=None):
            return ahora if tz is not None else ahora.replace(tzinfo=None)

    monkeypatch.setattr(modulo_perfil, "datetime", RelojFijo)
    monkeypatch.setattr(modulo_desafios, "utc_now", lambda: ahora)
    cliente = client_for(user_id)
    asignacion = insertar_asignacion(user_id, semana, "OBJETIVO_CONSCIENTE")
    for offset in range(4):
        crear_cobertura(user_id, semana + timedelta(days=offset))

    inicial = cliente.get(URL, params={"week_start": semana.isoformat()}).json()["data"][0]
    assert inicial["progress"]["current"] == 4
    assert inicial["progress"]["details"]["dias_cumplidos"] == 4
    assert inicial["completed"] is True
    assert inicial["completed_at"] == "2026-10-16T00:00:00Z"
    assert inicial["progress"]["details"]["historial_incompleto"] is True
    assert scalar(
        "SELECT avance_actual FROM desafio_semanal WHERE desafio_semanal_id = :id",
        id=asignacion,
    ) == 4

    # Eventos tardíos confirmados: el consumo original de cada día supera el límite de 60 min.
    for offset in range(4):
        crear_uso(
            user_id,
            datetime(2026, 10, 12, 10, tzinfo=UTC) + timedelta(days=offset),
            3601,
        )
    run(
        "UPDATE evento_uso SET fecha_recepcion = '2026-10-18T13:00:00Z' WHERE usuario_id = :u",
        u=user_id,
    )

    # El perfil corrige en solo lectura, antes de que #45 persista la corrección.
    perfil = cliente.get("/api/v1/me")
    assert perfil.status_code == 200
    assert perfil.json()["data"]["gamification"]["challenge_completed"] is False
    parche = cliente.patch("/api/v1/me", headers={"If-Match": '"1"'}, json={"name": "Belén"})
    assert parche.status_code == 200
    assert parche.json()["data"]["gamification"]["challenge_completed"] is False
    fila = scalar(
        """SELECT avance_actual || ':' || completado::text || ':' ||
                  to_char(fecha_completado AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
             FROM desafio_semanal WHERE desafio_semanal_id = :id""",
        id=asignacion,
    )
    assert fila == "4:true:2026-10-16T00:00:00Z"
    assert scalar("SELECT count(*) FROM recompensa") == 0
    assert scalar("SELECT count(*) FROM decision_recompensa") == 0
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0
    assert scalar("SELECT count(*) FROM racha_usuario") == 0

    # #45 recalcula, persiste la revocación y mantiene coherencia de la respuesta y la fila.
    corregido = cliente.get(URL, params={"week_start": semana.isoformat()}).json()["data"][0]
    assert corregido["progress"]["current"] == 0
    assert corregido["progress"]["details"]["dias_cumplidos"] == 0
    assert corregido["progress"]["details"]["fechas_cumplidas"] == []
    assert corregido["progress"]["details"]["dias_incumplidos"] == [
        "2026-10-12", "2026-10-13", "2026-10-14", "2026-10-15",
    ]
    assert corregido["progress"]["details"]["historial_incompleto"] is True
    assert corregido["completed"] is False
    assert corregido["completed_at"] is None
    persistida = scalar(
        """SELECT avance_actual || ':' || completado::text || ':' ||
                  coalesce(fecha_completado::text, 'NULL')
             FROM desafio_semanal WHERE desafio_semanal_id = :id""",
        id=asignacion,
    )
    assert persistida == "0:false:NULL"
    assert cliente.get("/api/v1/me").json()["data"]["gamification"]["challenge_completed"] is False


def test_evidencia_faltante_sin_contradiccion_conserva_finalizacion_previa(
    monkeypatch, user_id,
):
    configurar(user_id, base=60)
    ahora = datetime(2026, 10, 18, 12, tzinfo=UTC)
    semana = date(2026, 10, 12)

    class RelojFijo(datetime):
        @classmethod
        def now(cls, tz=None):
            return ahora if tz is not None else ahora.replace(tzinfo=None)

    monkeypatch.setattr(modulo_perfil, "datetime", RelojFijo)
    monkeypatch.setattr(modulo_desafios, "utc_now", lambda: ahora)
    cliente = client_for(user_id)
    asignacion = insertar_asignacion(user_id, semana, "OBJETIVO_CONSCIENTE")
    for offset in range(4):
        crear_cobertura(user_id, semana + timedelta(days=offset))

    inicial = cliente.get(URL, params={"week_start": semana.isoformat()}).json()["data"][0]
    assert inicial["completed"] is True
    assert inicial["completed_at"] == "2026-10-16T00:00:00Z"
    assert inicial["progress"]["current"] == 4

    # Se pierde la cobertura de un día acreditado sin evidencia confirmada contradictoria.
    run(
        """DELETE FROM evento_cobertura
            WHERE usuario_id = :u AND inicio_intervalo >= '2026-10-12T00:00:00Z'
              AND inicio_intervalo < '2026-10-13T00:00:00Z'""",
        u=user_id,
    )
    parcial = cliente.get(URL, params={"week_start": semana.isoformat()}).json()["data"][0]
    assert parcial["progress"]["current"] == 3
    assert parcial["progress"]["details"]["dias_cumplidos"] == 3
    assert "2026-10-12" in parcial["progress"]["details"]["dias_sin_acreditar"]
    assert parcial["completed"] is True
    assert parcial["completed_at"] == "2026-10-16T00:00:00Z"
    assert parcial["progress"]["details"]["historial_incompleto"] is True
    assert scalar(
        "SELECT avance_actual FROM desafio_semanal WHERE desafio_semanal_id = :id",
        id=asignacion,
    ) == 3
    assert scalar(
        "SELECT completado FROM desafio_semanal WHERE desafio_semanal_id = :id",
        id=asignacion,
    ) is True

    # Si falta toda la evidencia de los cuatro días, la finalización previa sigue compatible.
    run(
        """DELETE FROM evento_cobertura
            WHERE usuario_id = :u AND inicio_intervalo >= '2026-10-12T00:00:00Z'
              AND inicio_intervalo < '2026-10-16T00:00:00Z'""",
        u=user_id,
    )
    perfil = cliente.get("/api/v1/me")
    assert perfil.json()["data"]["gamification"]["challenge_completed"] is True
    parche = cliente.patch("/api/v1/me", headers={"If-Match": '"1"'}, json={"name": "Belén"})
    assert parche.status_code == 200
    assert parche.json()["data"]["gamification"]["challenge_completed"] is True
    assert scalar(
        """SELECT avance_actual || ':' || completado::text
             FROM desafio_semanal WHERE desafio_semanal_id = :id""",
        id=asignacion,
    ) == "3:true"
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0
    assert scalar("SELECT count(*) FROM racha_usuario") == 0

    sin_evidencia = cliente.get(URL, params={"week_start": semana.isoformat()}).json()["data"][0]
    assert sin_evidencia["progress"]["current"] == 0
    assert sin_evidencia["progress"]["details"]["dias_cumplidos"] == 0
    assert sin_evidencia["completed"] is True
    assert sin_evidencia["completed_at"] == "2026-10-16T00:00:00Z"
    assert sin_evidencia["progress"]["details"]["historial_incompleto"] is True
    persistida = scalar(
        """SELECT avance_actual || ':' || completado::text || ':' ||
                  to_char(fecha_completado AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
             FROM desafio_semanal WHERE desafio_semanal_id = :id""",
        id=asignacion,
    )
    assert persistida == "0:true:2026-10-16T00:00:00Z"
