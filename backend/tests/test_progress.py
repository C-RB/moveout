import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.modules.gamification.application import challenge_service as modulo_desafios
from app.modules.gamification.application import progress_service as modulo_progreso
from app.modules.gamification.infrastructure.trophy_repository import SqlTrophyRepository
from app.shared.database import engine
from app.shared.logical_day import dia_logico_de_fecha
from conftest import client_for, create_exercise, create_user, run

URL = "/api/v1/gamification/progress"
AHORA = datetime(2026, 10, 15, 12, 0, tzinfo=UTC)
ALTA = datetime(2026, 10, 1, 0, 0, tzinfo=UTC)
APP = "com.app.ejemplo"
EJERCICIO = "ESTIRAMIENTO_RAPIDO"


def scalar(statement: str, **valores):
    with engine.connect() as conexion:
        return conexion.execute(text(statement), valores).scalar_one()


def fijar_reloj(monkeypatch, ahora: datetime):
    monkeypatch.setattr(modulo_desafios, "utc_now", lambda: ahora)
    monkeypatch.setattr(modulo_progreso, "utc_now", lambda: ahora)


def configurar(
    usuario,
    *,
    zona: str = "UTC",
    reinicio: str = "00:00",
    apps: tuple[str, ...] = (APP,),
    base: int = 60,
    fecha: str = "2026-09-01T00:00:00Z",
    alta: datetime | None = ALTA,
):
    if alta is not None:
        run(
            "UPDATE usuario SET fecha_registro = :fecha WHERE usuario_id = :usuario",
            usuario=usuario,
            fecha=alta,
        )
    run(
        """INSERT INTO configuracion (usuario_id, zona_horaria, fecha_actualizacion)
           VALUES (:usuario, :zona, :fecha)""",
        usuario=usuario,
        zona=zona,
        fecha=fecha,
    )
    run(
        "INSERT INTO version_configuracion_usuario (usuario_id) VALUES (:usuario)",
        usuario=usuario,
    )
    run(
        """INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, fecha_actualizacion)
           VALUES (:usuario, :base, :reinicio, true, 2, :fecha)""",
        usuario=usuario,
        base=base,
        reinicio=reinicio,
        fecha=fecha,
    )
    for app_package in apps:
        run(
            "INSERT INTO limite_diario_app (usuario_id, paquete_app) VALUES (:usuario, :app)",
            usuario=usuario,
            app=app_package,
        )


def crear_cobertura_intervalo(
    usuario,
    inicio: datetime,
    fin: datetime,
    *,
    app_package: str = APP,
    estado: str = "AVAILABLE",
):
    run(
        """INSERT INTO evento_cobertura (evento_cobertura_id, usuario_id, paquete_app,
               inicio_intervalo, fin_intervalo, estado_monitoreo, version_configuracion,
               fecha_ocurrencia, fecha_recepcion)
           VALUES (gen_random_uuid(), :usuario, :app, :inicio, :fin, :estado, 1, :fin, :fin)""",
        usuario=usuario,
        app=app_package,
        inicio=inicio,
        fin=fin,
        estado=estado,
    )


def crear_cobertura_dia(
    usuario,
    dia: date,
    *,
    zona: str = "UTC",
    reinicio: str = "00:00",
    apps: tuple[str, ...] = (APP,),
    desde_frac: float = 0.0,
    hasta_frac: float = 1.0,
    estado: str = "AVAILABLE",
):
    jornada = dia_logico_de_fecha(dia, zona, time.fromisoformat(reinicio))
    duracion = jornada.ends_at - jornada.starts_at
    inicio = jornada.starts_at + duracion * desde_frac
    fin = jornada.starts_at + duracion * hasta_frac
    for app_package in apps:
        crear_cobertura_intervalo(
            usuario, inicio, fin, app_package=app_package, estado=estado,
        )


def cubrir_dias(
    usuario,
    desde: date,
    hasta_exclusivo: date,
    *,
    zona: str = "UTC",
    reinicio: str = "00:00",
    apps: tuple[str, ...] = (APP,),
):
    dia = desde
    while dia < hasta_exclusivo:
        crear_cobertura_dia(usuario, dia, zona=zona, reinicio=reinicio, apps=apps)
        dia += timedelta(days=1)


def crear_uso(usuario, inicio: datetime, segundos: int, *, app_package: str = APP):
    fin = inicio + timedelta(seconds=max(segundos, 1))
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion,
               fin_sesion, fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (gen_random_uuid(), :usuario, :app, :inicio, :fin, :fin, :segundos, 1, 1)""",
        usuario=usuario,
        app=app_package,
        inicio=inicio,
        fin=fin,
        segundos=segundos,
    )


def crear_intervencion(
    usuario,
    ocurrida: datetime,
    *,
    estado: str = "PENDING",
):
    evento_id, intervencion_id = uuid.uuid4(), uuid.uuid4()
    # Sesión de duración cero: identifica la detección sin aportar consumo atribuible.
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion,
               fin_sesion, fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :usuario, :app, :instante, :instante, :instante, 0, 0, 1)""",
        id=evento_id,
        usuario=usuario,
        app=APP,
        instante=ocurrida,
    )
    run(
        """INSERT INTO intervencion (intervencion_id, usuario_id, evento_uso_id,
               por_limite_diario, nivel_solicitado, nivel_aplicado, estado_intervencion,
               fecha_creacion)
           VALUES (:id, :usuario, :evento, true, 'SUAVE', 'SUAVE', :estado, :instante)""",
        id=intervencion_id,
        usuario=usuario,
        evento=evento_id,
        estado=estado,
        instante=ocurrida,
    )
    return intervencion_id


def crear_entrega(
    intervencion_id: uuid.UUID,
    ocurrida: datetime,
    desenlace: str,
):
    run(
        """INSERT INTO evento_entrega (evento_entrega_id, intervencion_id, canal,
               desenlace_entrega, nivel_solicitado, nivel_aplicado, fecha_ocurrencia)
           VALUES (gen_random_uuid(), :intervencion, 'NOTIFICATION', :desenlace,
                   'SUAVE', 'SUAVE', :instante)""",
        intervencion=intervencion_id,
        desenlace=desenlace,
        instante=ocurrida,
    )


def crear_interaccion(
    usuario,
    intervencion_id: uuid.UUID,
    ocurrida: datetime,
    *,
    accion: str = "ACCEPT_PAUSE",
):
    evento_id = uuid.uuid4()
    run(
        """INSERT INTO operacion_idempotente (usuario_id, operacion_id, tipo_operacion, recurso_id)
           VALUES (:usuario, :evento, 'INTERVENTION_EVENT', :intervencion)""",
        usuario=usuario,
        evento=evento_id,
        intervencion=intervencion_id,
    )
    run(
        """INSERT INTO evento_intervencion (usuario_id, evento_id, intervencion_id,
               fecha_ocurrencia, accion)
           VALUES (:usuario, :evento, :intervencion, :instante, :accion)""",
        usuario=usuario,
        evento=evento_id,
        intervencion=intervencion_id,
        instante=ocurrida,
        accion=accion,
    )


def crear_pausa(
    usuario,
    ejercicio_id: uuid.UUID,
    inicio: datetime,
    *,
    intervencion: uuid.UUID | None = None,
    resultado_en: datetime | None = None,
    desenlace: str = "COMPLETED",
    actividad: bool | None = None,
    fecha_recepcion: datetime | None = None,
):
    pausa_id, resultado_id = uuid.uuid4(), uuid.uuid4()
    origen = "INTERVENTION" if intervencion is not None else "MANUAL"
    actividad = (desenlace == "COMPLETED") if actividad is None else actividad
    run(
        """INSERT INTO pausa (pausa_id, usuario_id, pausa_local_id, ejercicio_id,
               intervencion_id, giro_ruleta_id, origen, tipo_pausa, metodo_verificacion,
               version_configuracion, estado_pausa, fecha_inicio, series_efectivas,
               repeticiones_efectivas, segundos_activos_efectivos, segundos_descanso_efectivos,
               duracion_estimada_segundos)
           VALUES (:id, :usuario, :local, :ejercicio, :intervencion, NULL, :origen, :tipo,
                   'MANUAL', 1, :estado, :inicio, 1, 5, NULL, 0, 20)""",
        id=pausa_id,
        usuario=usuario,
        local=uuid.uuid4(),
        ejercicio=ejercicio_id,
        intervencion=intervencion,
        origen=origen,
        tipo=EJERCICIO,
        estado="COMPLETED" if desenlace == "COMPLETED" else "STARTED",
        inicio=inicio,
    )
    ocurrencia = resultado_en or (inicio + timedelta(seconds=20))
    run(
        """INSERT INTO resultado_pausa (resultado_pausa_id, pausa_id, metodo,
               desenlace_pausa, repeticiones_contadas, series_completadas, segundos_activos,
               actividad_cumplida, fecha_ocurrencia, fecha_recepcion)
           VALUES (:id, :pausa, 'MANUAL', :desenlace, :reps, :series, :segundos, :actividad,
                   :ocurrencia, coalesce(:recepcion, :ocurrencia))""",
        id=resultado_id,
        pausa=pausa_id,
        desenlace=desenlace,
        reps=5 if actividad else 0,
        series=1 if actividad else 0,
        segundos=20 if actividad else 0,
        actividad=actividad,
        ocurrencia=ocurrencia,
        recepcion=fecha_recepcion,
    )
    return pausa_id, resultado_id


def crear_recompensa(
    usuario,
    dia_logico: date,
    *,
    minutos: int = 5,
    fecha_otorgamiento: datetime | None = None,
):
    evento_id, intervencion_id, giro_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    antiguo = datetime(2020, 1, 1, tzinfo=UTC)
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion,
               fin_sesion, fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :usuario, :app, :antiguo, :antiguo, :antiguo, 0, 0, 1)""",
        id=evento_id,
        usuario=usuario,
        app=APP,
        antiguo=antiguo,
    )
    run(
        """INSERT INTO intervencion (intervencion_id, usuario_id, evento_uso_id,
               por_limite_diario, nivel_solicitado, nivel_aplicado, estado_intervencion,
               fecha_creacion)
           VALUES (:id, :usuario, :evento, true, 'SUAVE', 'SUAVE', 'PENDING', :antiguo)""",
        id=intervencion_id,
        usuario=usuario,
        evento=evento_id,
        antiguo=antiguo,
    )
    numero, multiplicador = (1, 1) if minutos == 5 else (3, 2)
    run(
        """INSERT INTO giro_ruleta (giro_ruleta_id, intervencion_id, numero_giro,
               multiplicador, tipo_resultado, minutos_premio, fecha_ocurrencia,
               fecha_validacion, aceptado)
           VALUES (:id, :intervencion, :numero, :multiplicador, 'TIME_PRIZE', :minutos,
                   :antiguo, :antiguo, true)""",
        id=giro_id,
        intervencion=intervencion_id,
        numero=numero,
        multiplicador=multiplicador,
        minutos=minutos,
        antiguo=antiguo,
    )
    run(
        """INSERT INTO recompensa (recompensa_id, usuario_id, operacion_id, giro_ruleta_id,
               dia_logico, minutos, fecha_otorgamiento)
           VALUES (gen_random_uuid(), :usuario, :operacion, :giro, :dia, :minutos,
                   coalesce(:otorgado, now()))""",
        usuario=usuario,
        operacion=uuid.uuid4(),
        giro=giro_id,
        dia=dia_logico,
        minutos=minutos,
        otorgado=fecha_otorgamiento,
    )


def crear_trofeo(nombre: str, *, secreto: bool = False) -> uuid.UUID:
    trofeo_id = uuid.uuid4()
    run(
        """INSERT INTO definicion_trofeo (trofeo_id, nombre, rareza, secreto, condicion, meta)
           VALUES (:id, :nombre, :rareza, :secreto, 'Condición', 1)""",
        id=trofeo_id,
        nombre=nombre,
        rareza="SECRETO" if secreto else "COMUN",
        secreto=secreto,
    )
    return trofeo_id


def asignar_trofeo(usuario, trofeo_id: uuid.UUID, *, desbloqueado: bool):
    run(
        """INSERT INTO trofeo_usuario (usuario_id, trofeo_id, avance_actual, fecha_desbloqueo)
           VALUES (:usuario, :trofeo, :avance, CASE WHEN :desbloqueado THEN now() END)""",
        usuario=usuario,
        trofeo=trofeo_id,
        avance=1 if desbloqueado else 0,
        desbloqueado=desbloqueado,
    )


def consultar(client):
    respuesta = client.get(URL)
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["data"]


@pytest.fixture
def ejercicio_id():
    return create_exercise("Ejercicio de progreso")


# --- Contrato: autenticación, validación y sobre exacto ---

def test_exige_autenticacion_antes_de_validar(client, user_id):
    configurar(user_id)
    assert TestClient(app).get(URL).status_code == 401
    assert TestClient(app, headers={"Authorization": "Bearer invalido"}).get(URL).status_code == 401
    assert TestClient(app).get(URL, params={"extra": "1"}).status_code == 401
    assert TestClient(app).request("GET", URL, content=b"{}").status_code == 401
    run("UPDATE sesion SET fecha_revocacion = now() WHERE usuario_id = :u", u=user_id)
    respuesta = client.get(URL)
    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["code"] == "UNAUTHENTICATED"
    assert scalar("SELECT count(*) FROM racha_usuario") == 0
    assert scalar("SELECT count(*) FROM desafio_semanal") == 0


def test_rechaza_query_y_cuerpo_no_vacios_con_422_sin_escrituras(client, user_id):
    configurar(user_id)
    casos = [
        client.get(URL, params={"extra": "1"}),
        client.get(URL, params={"extra": ""}),
        client.get(URL + "?extra=1&extra=2"),
        client.request("GET", URL, content=b"{}", headers={"content-type": "application/json"}),
        client.request("GET", URL, content=b"null", headers={"content-type": "application/json"}),
        client.request("GET", URL, content=b"texto", headers={"content-type": "text/plain"}),
    ]
    for respuesta in casos:
        assert respuesta.status_code == 422, respuesta.text
        assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"
    duplicado = casos[2].json()["error"]["details"]
    assert any(detalle["issue"] == "duplicate" for detalle in duplicado)
    assert scalar("SELECT count(*) FROM racha_usuario") == 0
    assert scalar("SELECT count(*) FROM desafio_semanal") == 0
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0

    vacio = client.request("GET", URL, content=b"")
    assert vacio.status_code == 200, vacio.text


def test_respuesta_tiene_sobre_exacto_sin_xp_y_calculated_at_utc(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)

    respuesta = client.get(URL)

    assert respuesta.status_code == 200, respuesta.text
    datos = respuesta.json()["data"]
    assert set(datos) == {
        "current_streak_days", "best_streak_days", "forgiveness_available",
        "consecutive_compliant_days_since_forgiveness", "active_challenge",
        "trophies_unlocked", "calculated_at",
    }
    assert datos["calculated_at"] == "2026-10-15T12:00:00Z"
    assert "xp_total" not in respuesta.text
    assert "xp_total" not in respuesta.json()["data"]
    assert set(datos["active_challenge"]) == {
        "id", "code", "name", "condition", "period", "progress", "completed", "completed_at",
    }
    assert set(datos["active_challenge"]["period"]) == {"from", "to", "time_zone"}
    assert set(datos["active_challenge"]["progress"]) == {"current", "target", "details"}
    assert datos["active_challenge"]["period"]["time_zone"] == "UTC"
    openapi = client.get("/openapi.json").json()
    respuestas = openapi["paths"]["/api/v1/gamification/progress"]["get"]["responses"]
    assert {"200", "401", "422", "500"} <= set(respuestas)


def test_dia_actual_abierto_no_se_acredita_y_sin_dias_cerrados_inicia_en_cero(
    monkeypatch, client, user_id,
):
    configurar(user_id, alta=datetime(2026, 10, 15, 0, 0, tzinfo=UTC))
    fijar_reloj(monkeypatch, AHORA)

    datos = consultar(client)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (0, 0)
    assert datos["forgiveness_available"] is False
    assert datos["consecutive_compliant_days_since_forgiveness"] == 0


def test_alta_en_frontera_incluye_el_dia_y_alta_interior_lo_excluye(monkeypatch):
    ahora = datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
    fijar_reloj(monkeypatch, ahora)
    en_frontera = create_user()
    configurar(en_frontera, alta=datetime(2026, 10, 1, 0, 0, tzinfo=UTC))
    crear_cobertura_dia(en_frontera, date(2026, 10, 1))
    interior = create_user()
    configurar(interior, alta=datetime(2026, 10, 1, 0, 1, tzinfo=UTC))
    crear_cobertura_dia(interior, date(2026, 10, 1))

    frontera = consultar(client_for(en_frontera))
    dentro = consultar(client_for(interior))

    assert (frontera["current_streak_days"], frontera["best_streak_days"]) == (1, 1)
    assert (dentro["current_streak_days"], dentro["best_streak_days"]) == (0, 0)


# --- Rachas, perdón y huecos ---

def test_primer_incumplimiento_usa_perdon_y_segundo_reinicia(monkeypatch, client, user_id):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 10))
    crear_uso(user_id, datetime(2026, 10, 8, 10, tzinfo=UTC), 3601)
    fijar_reloj(monkeypatch, datetime(2026, 10, 9, 0, 0, tzinfo=UTC))

    primera = consultar(client)

    assert primera["current_streak_days"] == 7
    assert primera["best_streak_days"] == 7
    assert primera["forgiveness_available"] is False
    assert primera["consecutive_compliant_days_since_forgiveness"] == 0
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0
    assert scalar("SELECT count(*) FROM recompensa") == 0

    crear_uso(user_id, datetime(2026, 10, 9, 10, tzinfo=UTC), 3601)
    fijar_reloj(monkeypatch, datetime(2026, 10, 10, 0, 0, tzinfo=UTC))
    segunda = consultar(client)
    assert segunda["current_streak_days"] == 0
    assert segunda["best_streak_days"] == 7
    assert segunda["forgiveness_available"] is False
    assert segunda["consecutive_compliant_days_since_forgiveness"] == 0


def test_perdon_se_recupera_al_septimo_dia_y_contador_supera_siete(monkeypatch, client, user_id):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 18))
    crear_uso(user_id, datetime(2026, 10, 8, 10, tzinfo=UTC), 3601)
    fijar_reloj(monkeypatch, datetime(2026, 10, 15, 0, 0, tzinfo=UTC))

    seis = consultar(client)
    assert (seis["current_streak_days"], seis["best_streak_days"]) == (13, 13)
    assert (seis["forgiveness_available"], seis["consecutive_compliant_days_since_forgiveness"]) == (False, 6)

    fijar_reloj(monkeypatch, datetime(2026, 10, 16, 0, 0, tzinfo=UTC))
    septimo = consultar(client)
    assert (septimo["current_streak_days"], septimo["best_streak_days"]) == (14, 14)
    assert (septimo["forgiveness_available"], septimo["consecutive_compliant_days_since_forgiveness"]) == (True, 7)

    fijar_reloj(monkeypatch, datetime(2026, 10, 17, 0, 0, tzinfo=UTC))
    octavo = consultar(client)
    assert (octavo["current_streak_days"], octavo["best_streak_days"]) == (15, 15)
    assert (octavo["forgiveness_available"], octavo["consecutive_compliant_days_since_forgiveness"]) == (True, 8)


def test_incumplimiento_sin_perdon_reinicia_y_conserva_mejor_racha(monkeypatch, client, user_id):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 6))
    crear_uso(user_id, datetime(2026, 10, 4, 10, tzinfo=UTC), 3601)
    fijar_reloj(monkeypatch, datetime(2026, 10, 6, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (1, 3)
    assert datos["forgiveness_available"] is False
    assert datos["consecutive_compliant_days_since_forgiveness"] == 1


def test_hueco_por_cobertura_parcial_corta_continuidad_y_conserva_mejor_racha(
    monkeypatch, client, user_id,
):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 4))
    crear_cobertura_dia(user_id, date(2026, 10, 4), hasta_frac=0.5)
    cubrir_dias(user_id, date(2026, 10, 5), date(2026, 10, 7))
    fijar_reloj(monkeypatch, datetime(2026, 10, 7, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (2, 3)
    assert datos["forgiveness_available"] is False
    assert datos["consecutive_compliant_days_since_forgiveness"] == 2
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0


def test_hueco_corta_racha_aunque_hubiera_perdon_y_no_simula_consumo(
    monkeypatch, client, user_id,
):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 8))
    cubrir_dias(user_id, date(2026, 10, 9), date(2026, 10, 17))
    fijar_reloj(monkeypatch, datetime(2026, 10, 12, 0, 0, tzinfo=UTC))

    con_hueco = consultar(client)

    assert (con_hueco["current_streak_days"], con_hueco["best_streak_days"]) == (3, 7)
    assert con_hueco["forgiveness_available"] is False
    assert con_hueco["consecutive_compliant_days_since_forgiveness"] == 3
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0

    fijar_reloj(monkeypatch, datetime(2026, 10, 16, 0, 0, tzinfo=UTC))
    recuperado = consultar(client)
    assert (recuperado["current_streak_days"], recuperado["best_streak_days"]) == (7, 7)
    assert recuperado["forgiveness_available"] is True
    assert recuperado["consecutive_compliant_days_since_forgiveness"] == 7


def test_evidencia_confirmada_demuestra_incumplimiento_aunque_falte_cobertura(
    monkeypatch, client, user_id, ejercicio_id,
):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 9))
    # Día 8 sin cobertura, pero con intervención recibida y sin pausa propuesta completada.
    intervencion = crear_intervencion(user_id, datetime(2026, 10, 8, 10, tzinfo=UTC))
    crear_entrega(intervencion, datetime(2026, 10, 8, 10, tzinfo=UTC), "PRESENTED")
    fijar_reloj(monkeypatch, datetime(2026, 10, 9, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    # Consume el perdón en vez de cortar la racha por un día INSUFICIENTE.
    assert (datos["current_streak_days"], datos["best_streak_days"]) == (7, 7)
    assert datos["forgiveness_available"] is False
    assert datos["consecutive_compliant_days_since_forgiveness"] == 0
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0
    assert ejercicio_id


def test_uso_sobre_limite_con_cobertura_parcial_es_no_cumplido(monkeypatch, client, user_id):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 8))
    crear_cobertura_dia(user_id, date(2026, 10, 8), hasta_frac=0.5)
    crear_uso(user_id, datetime(2026, 10, 8, 10, tzinfo=UTC), 3601)
    # Repite los 7 días previos para observar si el día 8 consume el perdón.
    fijar_reloj(monkeypatch, datetime(2026, 10, 9, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (7, 7)
    assert datos["forgiveness_available"] is False
    assert datos["consecutive_compliant_days_since_forgiveness"] == 0


def test_limite_ausente_deja_dias_insuficientes_y_primer_guardado_mediado(
    monkeypatch, user_id,
):
    ahora = datetime(2026, 10, 4, 0, 0, tzinfo=UTC)
    fijar_reloj(monkeypatch, ahora)
    sin_limite = create_user()
    configurar(sin_limite, alta=datetime(2026, 10, 1, 0, 0, tzinfo=UTC))
    run("DELETE FROM limite_diario WHERE usuario_id = :u", u=sin_limite)
    cubrir_dias(sin_limite, date(2026, 10, 1), date(2026, 10, 4))

    datos_sin = consultar(client_for(sin_limite))
    assert (datos_sin["current_streak_days"], datos_sin["best_streak_days"]) == (0, 0)

    guardado = create_user()
    configurar(
        guardado,
        alta=datetime(2026, 10, 1, 0, 0, tzinfo=UTC),
        fecha="2026-10-02T12:00:00Z",
    )
    cubrir_dias(guardado, date(2026, 10, 1), date(2026, 10, 4))

    datos_guardado = consultar(client_for(guardado))
    # Los días 1 y 2 no tienen límite verificable; el 3 sí y acredita la racha.
    assert (datos_guardado["current_streak_days"], datos_guardado["best_streak_days"]) == (1, 1)


def test_cambio_de_limite_en_la_frontera_usa_la_configuracion_de_cada_dia(
    monkeypatch, client, user_id,
):
    configurar(user_id, base=60)
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:u, 90, '00:00', true, 2, '2026-10-03T00:00:00Z')""",
        u=user_id,
    )
    run(
        "INSERT INTO limite_diario_pendiente_app (usuario_id, paquete_app) VALUES (:u, :app)",
        u=user_id, app=APP,
    )
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 4))
    crear_uso(user_id, datetime(2026, 10, 1, 10, tzinfo=UTC), 3500)
    crear_uso(user_id, datetime(2026, 10, 2, 10, tzinfo=UTC), 3601)
    crear_uso(user_id, datetime(2026, 10, 3, 10, tzinfo=UTC), 5000)
    fijar_reloj(monkeypatch, datetime(2026, 10, 4, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    # Día 1 cumple (60'), día 2 incumple (60'), día 3 cumple (90' efectivos).
    assert (datos["current_streak_days"], datos["best_streak_days"]) == (1, 1)


def test_cambio_de_limite_intradia_deja_el_dia_insuficiente(monkeypatch, client, user_id):
    configurar(user_id, base=60)
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:u, 90, '00:00', true, 2, '2026-10-02T12:00:00Z')""",
        u=user_id,
    )
    run(
        "INSERT INTO limite_diario_pendiente_app (usuario_id, paquete_app) VALUES (:u, :app)",
        u=user_id, app=APP,
    )
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 3))
    fijar_reloj(monkeypatch, datetime(2026, 10, 3, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (0, 1)


def test_configuracion_historica_sobrescrita_sin_marca_corta_sin_fabricar(
    monkeypatch, client, user_id,
):
    configurar(user_id, zona="UTC")
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 5))
    run(
        """UPDATE configuracion
              SET version_registro = 3, zona_vigente_desde = '2026-10-03T00:00:00Z'
            WHERE usuario_id = :u""",
        u=user_id,
    )
    fijar_reloj(monkeypatch, datetime(2026, 10, 5, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    # Los días 1 y 2 no tienen zona verificable; el 3 y 4 sí.
    assert (datos["current_streak_days"], datos["best_streak_days"]) == (2, 2)


def test_frontera_de_zona_y_hora_de_reinicio_atribuye_uso_al_dia_logico(
    monkeypatch, client, user_id,
):
    configurar(user_id, zona="America/Santiago", reinicio="04:00")
    jornada_2 = dia_logico_de_fecha(date(2026, 10, 2), "America/Santiago", time(4, 0))
    jornada_4 = dia_logico_de_fecha(date(2026, 10, 4), "America/Santiago", time(4, 0))
    run(
        "UPDATE usuario SET fecha_registro = :fecha WHERE usuario_id = :u",
        fecha=jornada_2.starts_at, u=user_id,
    )
    cubrir_dias(
        user_id, date(2026, 10, 2), date(2026, 10, 4),
        zona="America/Santiago", reinicio="04:00",
    )
    # Las 02:00 UTC del día 3 todavía pertenecen al día lógico 2 (reinicio 04:00 local).
    crear_uso(
        user_id, datetime(2026, 10, 3, 2, 0, tzinfo=UTC), 3601,
    )
    fijar_reloj(monkeypatch, jornada_4.starts_at)

    datos = consultar(client)

    # Día lógico 2 supera el límite; el día 3 cumple y continúa con racha 1.
    assert (datos["current_streak_days"], datos["best_streak_days"]) == (1, 1)
    assert datos["active_challenge"]["period"]["time_zone"] == "America/Santiago"


def test_pausa_tardia_antes_del_reinicio_conserva_el_dia_de_origen(
    monkeypatch, client, user_id, ejercicio_id,
):
    configurar(user_id, zona="UTC", reinicio="04:00")
    alta = datetime(2026, 10, 2, 4, 0, tzinfo=UTC)
    run("UPDATE usuario SET fecha_registro = :fecha WHERE usuario_id = :u", fecha=alta, u=user_id)
    cubrir_dias(
        user_id, date(2026, 10, 2), date(2026, 10, 4), zona="UTC", reinicio="04:00",
    )
    intervencion = crear_intervencion(user_id, datetime(2026, 10, 2, 10, tzinfo=UTC))
    crear_entrega(intervencion, datetime(2026, 10, 2, 10, tzinfo=UTC), "PRESENTED")
    # Resultado anterior al reinicio (04:00 UTC), recibido después por sincronización tardía.
    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 2, 11, tzinfo=UTC),
        intervencion=intervencion,
        resultado_en=datetime(2026, 10, 3, 3, 0, tzinfo=UTC),
        fecha_recepcion=datetime(2026, 10, 3, 6, 0, tzinfo=UTC),
    )
    fijar_reloj(monkeypatch, datetime(2026, 10, 4, 4, 0, tzinfo=UTC))

    datos = consultar(client)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (2, 2)


def test_hueco_al_cierre_corta_la_racha_actual_y_conserva_mejor_racha(
    monkeypatch, client, user_id,
):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 4))
    crear_cobertura_dia(user_id, date(2026, 10, 4), hasta_frac=0.5)
    fijar_reloj(monkeypatch, datetime(2026, 10, 5, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (0, 3)
    assert datos["forgiveness_available"] is False
    assert datos["consecutive_compliant_days_since_forgiveness"] == 0


# --- Evidencia tardía, recompensas y correcciones ---

def test_evento_y_recompensa_tardios_se_atribuyen_al_dia_original(monkeypatch, client, user_id):
    configurar(user_id, base=60)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 4))
    crear_uso(user_id, datetime(2026, 10, 1, 10, tzinfo=UTC), 3500)
    crear_uso(user_id, datetime(2026, 10, 2, 10, tzinfo=UTC), 3900)
    crear_recompensa(
        user_id, date(2026, 10, 2), minutos=5,
        fecha_otorgamiento=datetime(2026, 10, 4, 5, tzinfo=UTC),
    )
    fijar_reloj(monkeypatch, datetime(2026, 10, 4, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    # Sin el premio atribuido al día 2, 3900 s superaría los 3600 s base.
    assert (datos["current_streak_days"], datos["best_streak_days"]) == (3, 3)


def test_evidencia_tardia_corrige_dias_previos_y_rebaja_mejor_racha(
    monkeypatch, client, user_id,
):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 4))
    fijar_reloj(monkeypatch, datetime(2026, 10, 4, 0, 0, tzinfo=UTC))

    inicial = consultar(client)
    assert (inicial["current_streak_days"], inicial["best_streak_days"]) == (3, 3)

    # Evento tardío con ocurrencia original del día 2 y recepción posterior.
    crear_uso(user_id, datetime(2026, 10, 2, 10, tzinfo=UTC), 3601)
    run(
        """UPDATE evento_uso
              SET fecha_recepcion = '2026-10-10T00:00:00Z'
            WHERE usuario_id = :u AND segundos_uso = 3601""",
        u=user_id,
    )

    corregido = consultar(client)
    assert (corregido["current_streak_days"], corregido["best_streak_days"]) == (1, 1)
    assert scalar(
        "SELECT mejor_racha FROM racha_usuario WHERE usuario_id = :u", u=user_id,
    ) == 1


def test_evidencia_tardia_anterior_al_primer_dia_acreditado_recalcula(
    monkeypatch, client, user_id,
):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 2), date(2026, 10, 4))
    fijar_reloj(monkeypatch, datetime(2026, 10, 4, 0, 0, tzinfo=UTC))

    inicial = consultar(client)
    assert (inicial["current_streak_days"], inicial["best_streak_days"]) == (2, 2)

    crear_cobertura_dia(user_id, date(2026, 10, 1))
    corregido = consultar(client)
    assert (corregido["current_streak_days"], corregido["best_streak_days"]) == (3, 3)


def test_decision_pendiente_o_denegada_y_recompensa_ajena_no_amplian_limite(
    monkeypatch, client, user_id, ejercicio_id,
):
    configurar(user_id, base=60)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 3))
    crear_uso(user_id, datetime(2026, 10, 1, 10, tzinfo=UTC), 3601)
    pausa_id, _ = crear_pausa(
        user_id, ejercicio_id, datetime(2020, 1, 1, tzinfo=UTC),
        resultado_en=datetime(2020, 1, 1, 0, 1, tzinfo=UTC),
    )
    run(
        """INSERT INTO decision_recompensa (decision_recompensa_id, usuario_id, pausa_id,
               motivo, fecha_decision)
           VALUES (gen_random_uuid(), :u, :pausa, 'PENDING_DEPENDENCY', '2026-10-01T12:00:00Z')""",
        u=user_id, pausa=pausa_id,
    )
    ajeno = create_user()
    configurar(ajeno)
    crear_recompensa(
        ajeno, date(2026, 10, 1), minutos=10,
        fecha_otorgamiento=datetime(2026, 10, 1, 12, tzinfo=UTC),
    )
    fijar_reloj(monkeypatch, datetime(2026, 10, 3, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (1, 1)


# --- Recepción acreditada y pausa propuesta ---

def test_recepcion_por_presented_exige_pausa_propuesta_el_mismo_dia(
    monkeypatch, client, user_id, ejercicio_id,
):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 3))
    intervencion = crear_intervencion(user_id, datetime(2026, 10, 1, 10, tzinfo=UTC))
    crear_entrega(intervencion, datetime(2026, 10, 1, 10, tzinfo=UTC), "PRESENTED")
    fijar_reloj(monkeypatch, datetime(2026, 10, 3, 0, 0, tzinfo=UTC))

    inicial = consultar(client)
    assert (inicial["current_streak_days"], inicial["best_streak_days"]) == (1, 1)
    assert inicial["consecutive_compliant_days_since_forgiveness"] == 1

    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 1, 10, 5, tzinfo=UTC),
        intervencion=intervencion,
    )
    corregido = consultar(client)
    assert (corregido["current_streak_days"], corregido["best_streak_days"]) == (2, 2)


@pytest.mark.parametrize("fuente", ["interaccion", "inicio_pausa"])
def test_recepcion_positiva_por_interaccion_o_inicio_de_pausa(
    monkeypatch, user_id, ejercicio_id, fuente,
):
    cliente = client_for(user_id)
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 4))
    fijar_reloj(monkeypatch, datetime(2026, 10, 4, 0, 0, tzinfo=UTC))
    # Los días 1 a 3 reciben una intervención positiva sin pausa completada.
    i1 = crear_intervencion(user_id, datetime(2026, 10, 1, 10, tzinfo=UTC))
    crear_entrega(i1, datetime(2026, 10, 1, 10, tzinfo=UTC), "PRESENTED")
    if fuente == "interaccion":
        i2 = crear_intervencion(user_id, datetime(2026, 10, 2, 10, tzinfo=UTC))
        crear_interaccion(user_id, i2, datetime(2026, 10, 2, 10, tzinfo=UTC))
        i3 = crear_intervencion(user_id, datetime(2026, 10, 3, 10, tzinfo=UTC))
        crear_entrega(i3, datetime(2026, 10, 3, 10, tzinfo=UTC), "PRESENTED")
        crear_pausa(
            user_id, ejercicio_id, datetime(2026, 10, 3, 10, 5, tzinfo=UTC),
            intervencion=i3, desenlace="ABANDONED", actividad=False,
        )
    else:
        i2 = crear_intervencion(user_id, datetime(2026, 10, 2, 10, tzinfo=UTC))
        crear_pausa(
            user_id, ejercicio_id, datetime(2026, 10, 2, 10, 5, tzinfo=UTC),
            intervencion=i2, desenlace="ABANDONED", actividad=False,
        )
        i3 = crear_intervencion(user_id, datetime(2026, 10, 3, 10, tzinfo=UTC))
        crear_entrega(i3, datetime(2026, 10, 3, 10, tzinfo=UTC), "PRESENTED")
        crear_pausa(
            user_id, ejercicio_id, datetime(2026, 10, 3, 10, 5, tzinfo=UTC),
            intervencion=i3, desenlace="ABANDONED", actividad=False,
        )

    datos = consultar(cliente)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (0, 0)


@pytest.mark.parametrize("estado", ["PENDING", "PAUSE_ACCEPTED"])
def test_estado_agregado_o_nivel_aplicado_sin_evidencia_no_acredita_recepcion(
    monkeypatch, user_id, estado,
):
    cliente = client_for(user_id)
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 9))
    crear_intervencion(user_id, datetime(2026, 10, 8, 10, tzinfo=UTC), estado=estado)
    fijar_reloj(monkeypatch, datetime(2026, 10, 9, 0, 0, tzinfo=UTC))

    datos = consultar(cliente)

    # Interpretarlo como recepción consumiría el perdón; como ambiguo corta la racha.
    assert (datos["current_streak_days"], datos["best_streak_days"]) == (0, 7)
    assert datos["forgiveness_available"] is False
    assert datos["consecutive_compliant_days_since_forgiveness"] == 0


def test_failed_no_acredita_recepcion_y_unknown_deja_recepcion_ambigua(
    monkeypatch, user_id,
):
    cliente = client_for(user_id)
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 3))
    i1 = crear_intervencion(user_id, datetime(2026, 10, 1, 10, tzinfo=UTC))
    crear_entrega(i1, datetime(2026, 10, 1, 10, tzinfo=UTC), "FAILED")
    i2 = crear_intervencion(user_id, datetime(2026, 10, 2, 10, tzinfo=UTC))
    crear_entrega(i2, datetime(2026, 10, 2, 10, tzinfo=UTC), "UNKNOWN")
    fijar_reloj(monkeypatch, datetime(2026, 10, 3, 0, 0, tzinfo=UTC))

    datos = consultar(cliente)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (0, 1)


def test_evidencia_contradictoria_presented_y_failed_acredita_recepcion(
    monkeypatch, user_id,
):
    cliente = client_for(user_id)
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 2))
    intervencion = crear_intervencion(user_id, datetime(2026, 10, 1, 10, tzinfo=UTC))
    crear_entrega(intervencion, datetime(2026, 10, 1, 10, tzinfo=UTC), "FAILED")
    crear_entrega(intervencion, datetime(2026, 10, 1, 10, 0, 1, tzinfo=UTC), "PRESENTED")
    fijar_reloj(monkeypatch, datetime(2026, 10, 2, 0, 0, tzinfo=UTC))

    datos = consultar(cliente)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (0, 0)


def test_pausa_manual_no_satisface_una_intervencion_recibida(
    monkeypatch, user_id, ejercicio_id,
):
    cliente = client_for(user_id)
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 2))
    intervencion = crear_intervencion(user_id, datetime(2026, 10, 1, 10, tzinfo=UTC))
    crear_entrega(intervencion, datetime(2026, 10, 1, 10, tzinfo=UTC), "PRESENTED")
    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 1, 10, 5, tzinfo=UTC),
        intervencion=None,
    )
    fijar_reloj(monkeypatch, datetime(2026, 10, 2, 0, 0, tzinfo=UTC))

    datos = consultar(cliente)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (0, 0)


def test_pausa_debe_completarse_el_mismo_dia_de_la_recepcion(
    monkeypatch, user_id, ejercicio_id,
):
    cliente = client_for(user_id)
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 4))
    # Día 1: recepción y pausa que cruza el reinicio y termina el día 2.
    a = crear_intervencion(user_id, datetime(2026, 10, 1, 23, 50, tzinfo=UTC))
    crear_entrega(a, datetime(2026, 10, 1, 23, 50, tzinfo=UTC), "PRESENTED")
    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 1, 23, 55, tzinfo=UTC),
        intervencion=a, resultado_en=datetime(2026, 10, 2, 0, 5, tzinfo=UTC),
        fecha_recepcion=datetime(2026, 10, 10, tzinfo=UTC),
    )
    # Día 2: otra intervención recibida, sin pausa propia; la pausa de A no la satisface.
    b = crear_intervencion(user_id, datetime(2026, 10, 2, 10, tzinfo=UTC))
    crear_entrega(b, datetime(2026, 10, 2, 10, tzinfo=UTC), "PRESENTED")
    # Día 3: pausa completada exactamente en la frontera del día 4.
    c = crear_intervencion(user_id, datetime(2026, 10, 3, 23, 50, tzinfo=UTC))
    crear_entrega(c, datetime(2026, 10, 3, 23, 50, tzinfo=UTC), "PRESENTED")
    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 3, 23, 55, tzinfo=UTC),
        intervencion=c, resultado_en=datetime(2026, 10, 4, 0, 0, tzinfo=UTC),
    )
    fijar_reloj(monkeypatch, datetime(2026, 10, 4, 0, 0, tzinfo=UTC))

    datos = consultar(cliente)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (0, 0)


def test_deteccion_y_recepcion_en_dias_distintos_usan_instantes_originales(
    monkeypatch, user_id, ejercicio_id,
):
    cliente = client_for(user_id)
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 3))
    intervencion = crear_intervencion(user_id, datetime(2026, 10, 1, 23, 59, tzinfo=UTC))
    crear_entrega(intervencion, datetime(2026, 10, 2, 0, 1, tzinfo=UTC), "PRESENTED")
    crear_pausa(
        user_id, ejercicio_id, datetime(2026, 10, 2, 0, 2, tzinfo=UTC),
        intervencion=intervencion,
        resultado_en=datetime(2026, 10, 2, 0, 3, tzinfo=UTC),
        fecha_recepcion=datetime(2026, 10, 12, tzinfo=UTC),
    )
    fijar_reloj(monkeypatch, datetime(2026, 10, 3, 0, 0, tzinfo=UTC))

    datos = consultar(cliente)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (2, 2)


# --- Persistencia, coherencia y aislamiento ---

def test_recalcula_racha_y_preserva_cumplimiento_diario(monkeypatch, client, user_id):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 3))
    run(
        """INSERT INTO racha_usuario (usuario_id, racha_actual, mejor_racha,
               perdon_disponible, dias_cumplidos_desde_perdon)
           VALUES (:u, 0, 10, true, 7)""",
        u=user_id,
    )
    run(
        """INSERT INTO cumplimiento_diario (usuario_id, dia_logico, cumplido, perdon_usado)
           VALUES (:u, '2026-10-01', false, true), (:u, '2026-10-02', false, false)""",
        u=user_id,
    )
    fijar_reloj(monkeypatch, datetime(2026, 10, 3, 0, 0, tzinfo=UTC))

    datos = consultar(client)

    assert (datos["current_streak_days"], datos["best_streak_days"]) == (2, 2)
    fila = scalar(
        """SELECT racha_actual || ':' || mejor_racha || ':' || perdon_disponible::text
                  || ':' || dias_cumplidos_desde_perdon
             FROM racha_usuario WHERE usuario_id = :u""",
        u=user_id,
    )
    assert fila == "2:2:false:2"
    preservadas = scalar(
        """SELECT string_agg(dia_logico::text || ':' || cumplido::text || ':' ||
                            perdon_usado::text, '|' ORDER BY dia_logico)
             FROM cumplimiento_diario WHERE usuario_id = :u""",
        u=user_id,
    )
    assert preservadas == "2026-10-01:false:true|2026-10-02:false:false"


def test_perfil_y_estado_de_reglas_leen_el_resumen_actualizado(monkeypatch, user_id):
    cliente = client_for(user_id)
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 3))
    trofeo = crear_trofeo("Primer paso")
    asignar_trofeo(user_id, trofeo, desbloqueado=True)
    fijar_reloj(monkeypatch, datetime(2026, 10, 3, 0, 0, tzinfo=UTC))

    datos = consultar(cliente)
    perfil = cliente.get("/api/v1/me")
    reglas = cliente.get("/api/v1/me/rules-state")

    assert perfil.status_code == 200
    assert reglas.status_code == 200
    assert perfil.json()["data"]["gamification"]["streak_days"] == datos["current_streak_days"] == 2
    assert perfil.json()["data"]["gamification"]["trophies_unlocked"] == datos["trophies_unlocked"] == 1
    assert reglas.json()["data"]["compliant_days"] == datos["current_streak_days"] == 2


def test_trofeos_cuenta_solo_desbloqueados_persistidos_del_propietario(
    monkeypatch, client, user_id,
):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    assert consultar(client)["trophies_unlocked"] == 0

    bloqueado = crear_trofeo("Bloqueado")
    asignar_trofeo(user_id, bloqueado, desbloqueado=False)
    assert consultar(client)["trophies_unlocked"] == 0

    run(
        """UPDATE trofeo_usuario SET avance_actual = 1, fecha_desbloqueo = now()
            WHERE usuario_id = :u AND trofeo_id = :t""",
        u=user_id, t=bloqueado,
    )
    assert consultar(client)["trophies_unlocked"] == 1

    secreto = crear_trofeo("Secreto", secreto=True)
    asignar_trofeo(user_id, secreto, desbloqueado=True)
    otro = create_user()
    configurar(otro)
    ajeno = crear_trofeo("Ajeno")
    asignar_trofeo(otro, ajeno, desbloqueado=True)
    pendiente = crear_trofeo("Pendiente")
    asignar_trofeo(user_id, pendiente, desbloqueado=False)

    assert consultar(client)["trophies_unlocked"] == 2


def test_aislamiento_por_propietario_en_eventos_rachas_desafio_y_trofeos(
    monkeypatch, user_id, ejercicio_id,
):
    cliente = client_for(user_id)
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 3))
    propio = crear_trofeo("Propio")
    asignar_trofeo(user_id, propio, desbloqueado=True)
    bloqueado = crear_trofeo("Propio bloqueado")
    asignar_trofeo(user_id, bloqueado, desbloqueado=False)

    otro = create_user()
    configurar(otro)
    cubrir_dias(otro, date(2026, 10, 1), date(2026, 10, 3))
    crear_uso(otro, datetime(2026, 10, 1, 10, tzinfo=UTC), 4000)
    intervencion = crear_intervencion(otro, datetime(2026, 10, 1, 10, tzinfo=UTC))
    crear_entrega(intervencion, datetime(2026, 10, 1, 10, tzinfo=UTC), "PRESENTED")
    crear_pausa(
        otro, ejercicio_id, datetime(2026, 10, 2, 10, 5, tzinfo=UTC),
        intervencion=None,
    )
    crear_recompensa(otro, date(2026, 10, 1), minutos=10)
    for nombre in ("Ajeno 1", "Ajeno 2"):
        trofeo = crear_trofeo(nombre)
        asignar_trofeo(otro, trofeo, desbloqueado=True)
    fijar_reloj(monkeypatch, datetime(2026, 10, 3, 0, 0, tzinfo=UTC))

    datos = consultar(cliente)
    datos_otro = consultar(client_for(otro))

    assert datos["trophies_unlocked"] == 1
    assert datos_otro["trophies_unlocked"] == 2
    assert datos["active_challenge"]["id"] != datos_otro["active_challenge"]["id"]
    # La evidencia ajena no altera la racha propia (2 días cumplidos).
    assert (datos["current_streak_days"], datos["best_streak_days"]) == (2, 2)


# --- Desafío vigente de #45, concurrencia y atomicidad ---

def test_desafio_vigente_se_materializa_y_comparte_identidad_con_45(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    semana = date(2026, 10, 12)

    datos = consultar(client)
    assert datos["active_challenge"] is not None
    assert scalar(
        "SELECT count(*) FROM desafio_semanal WHERE usuario_id = :u AND semana_inicio = :s",
        u=user_id, s=semana,
    ) == 1

    listado = client.get("/api/v1/gamification/challenges")
    assert listado.status_code == 200
    de_45 = listado.json()["data"][0]
    assert de_45 == datos["active_challenge"]
    assert scalar(
        "SELECT count(*) FROM desafio_semanal WHERE usuario_id = :u AND semana_inicio = :s",
        u=user_id, s=semana,
    ) == 1


def test_desafio_vigente_comparte_progreso_persistido_con_45(
    monkeypatch, user_id, ejercicio_id,
):
    cliente = client_for(user_id)
    configurar(user_id)
    semana = date(2026, 10, 12)
    fijar_reloj(monkeypatch, AHORA)
    run(
        """INSERT INTO desafio_semanal (desafio_semanal_id, usuario_id, codigo_desafio,
               semana_inicio, avance_actual, completado, fecha_completado)
           VALUES (gen_random_uuid(), :u, 'SEMANA_EN_MOVIMIENTO', :semana, 0, false, NULL)""",
        u=user_id, semana=semana,
    )
    intervencion = crear_intervencion(user_id, datetime(2026, 10, 12, 10, tzinfo=UTC))
    for indice, dia in enumerate((12, 13, 14, 14, 14)):
        crear_pausa(
            user_id, ejercicio_id,
            datetime(2026, 10, dia, 11 + indice, tzinfo=UTC),
            intervencion=intervencion,
        )

    datos = consultar(cliente)
    assert datos["active_challenge"]["code"] == "SEMANA_EN_MOVIMIENTO"
    assert datos["active_challenge"]["completed"] is True
    assert datos["active_challenge"]["progress"]["current"] == 5
    fila = scalar(
        """SELECT avance_actual || ':' || completado::text
             FROM desafio_semanal WHERE usuario_id = :u AND semana_inicio = :s""",
        u=user_id, s=semana,
    )
    assert fila == "5:true"
    de_45 = cliente.get("/api/v1/gamification/challenges").json()["data"][0]
    assert de_45 == datos["active_challenge"]


def test_desafio_con_periodo_no_verificable_devuelve_null_y_conserva_asignacion(
    monkeypatch, client, user_id,
):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 16))
    semana = date(2026, 10, 12)
    asignacion = uuid.uuid4()
    run(
        """INSERT INTO desafio_semanal (desafio_semanal_id, usuario_id, codigo_desafio,
               semana_inicio, avance_actual, completado, fecha_completado)
           VALUES (:id, :u, 'SEMANA_EN_MOVIMIENTO', :semana, 0, false, NULL)""",
        id=asignacion, u=user_id, semana=semana,
    )
    run(
        """UPDATE configuracion
              SET version_registro = 3, zona_vigente_desde = '2026-10-14T00:00:00Z'
            WHERE usuario_id = :u""",
        u=user_id,
    )
    fijar_reloj(monkeypatch, AHORA)

    datos = consultar(client)

    assert datos["active_challenge"] is None
    assert scalar(
        """SELECT avance_actual || ':' || completado::text
             FROM desafio_semanal WHERE desafio_semanal_id = :id""",
        id=asignacion,
    ) == "0:false"


def test_desafio_con_semana_actual_no_verificable_devuelve_null(monkeypatch, client, user_id):
    configurar(user_id)
    run(
        """UPDATE configuracion
              SET zona_vigente_desde = '2026-10-20T00:00:00Z'
            WHERE usuario_id = :u""",
        u=user_id,
    )
    fijar_reloj(monkeypatch, AHORA)

    datos = consultar(client)

    assert datos["active_challenge"] is None
    assert datos["calculated_at"] == "2026-10-15T12:00:00Z"


def test_concurrencia_entre_44_y_45_conserva_una_sola_asignacion(monkeypatch, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch, AHORA)
    barrera = Barrier(3, timeout=10)

    def pedir(ruta: str):
        cliente = client_for(user_id)
        barrera.wait()
        return cliente.get(ruta)

    with ThreadPoolExecutor(max_workers=3) as grupo:
        respuestas = list(grupo.map(pedir, [URL, URL, "/api/v1/gamification/challenges"]))
    assert all(respuesta.status_code == 200 for respuesta in respuestas), [
        respuesta.text for respuesta in respuestas
    ]
    ids = [
        respuesta.json()["data"]["active_challenge"]["id"]
        if "active_challenge" in respuesta.json()["data"]
        else respuesta.json()["data"][0]["id"]
        for respuesta in respuestas
    ]
    assert len(set(ids)) == 1
    assert scalar(
        """SELECT count(*) FROM desafio_semanal
            WHERE usuario_id = :u AND semana_inicio = '2026-10-12'""",
        u=user_id,
    ) == 1
    assert scalar("SELECT count(*) FROM racha_usuario WHERE usuario_id = :u", u=user_id) == 1


def test_reversion_atomica_ante_fallo_inesperado(monkeypatch, client, user_id):
    configurar(user_id)
    cubrir_dias(user_id, date(2026, 10, 1), date(2026, 10, 3))
    run(
        """INSERT INTO racha_usuario (usuario_id, racha_actual, mejor_racha,
               perdon_disponible, dias_cumplidos_desde_perdon)
           VALUES (:u, 5, 5, false, 0)""",
        u=user_id,
    )
    fijar_reloj(monkeypatch, datetime(2026, 10, 3, 0, 0, tzinfo=UTC))

    def fallar(self, usuario):
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(SqlTrophyRepository, "count_unlocked", fallar)

    respuesta = TestClient(
        app, headers=client.headers, raise_server_exceptions=False,
    ).get(URL)

    assert respuesta.status_code == 500
    assert respuesta.json()["error"]["code"] == "INTERNAL_ERROR"
    assert scalar(
        "SELECT racha_actual FROM racha_usuario WHERE usuario_id = :u", u=user_id,
    ) == 5
    assert scalar("SELECT count(*) FROM desafio_semanal") == 0
    assert scalar("SELECT count(*) FROM cumplimiento_diario") == 0
