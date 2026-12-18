import uuid
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app.main import app
from app.modules.usage.application import promedios_semanales as modulo_promedios
from app.modules.usage.application.promedios_semanales import PromediosSemanales
from app.modules.usage.domain.promedios_semanales import (
    DiaVentana,
    cobertura_del_dia,
    promedio_diario,
    redondear_a_centesimos,
)
from app.shared.database import engine
from app.shared.logical_day import calcular_dia_logico, dia_logico_de_fecha
from conftest import client_for, create_user, run

URL = "/api/v1/usage/weekly-averages"
APP = "com.app.ejemplo"
AHORA = datetime(2026, 10, 15, 12, 0, tzinfo=UTC)


def utc_text(instante: datetime) -> str:
    return instante.astimezone(UTC).isoformat().replace("+00:00", "Z")


def fijar_reloj(monkeypatch, ahora: datetime = AHORA) -> None:
    monkeypatch.setattr(modulo_promedios, "utc_now", lambda: ahora)


def dia(offset: int, *, zona: str = "UTC", reinicio: time = time(0, 0), ahora: datetime = AHORA):
    hoy = calcular_dia_logico(ahora, zona, reinicio)
    return dia_logico_de_fecha(hoy.logical_day - timedelta(days=offset), zona, reinicio)


def configurar(usuario, *, zona: str = "UTC", reinicio: str | None = "00:00") -> None:
    run(
        """INSERT INTO configuracion (usuario_id, zona_horaria, fecha_actualizacion)
           VALUES (:usuario, :zona, '2026-01-01T00:00:00Z')""",
        usuario=usuario,
        zona=zona,
    )
    run("INSERT INTO version_configuracion_usuario (usuario_id) VALUES (:usuario)", usuario=usuario)
    if reinicio is not None:
        run(
            """INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio, fecha_actualizacion)
               VALUES (:usuario, 60, :reinicio, '2026-01-01T00:00:00Z')""",
            usuario=usuario,
            reinicio=reinicio,
        )


def insertar_sesion(
    usuario,
    inicio: datetime,
    fin: datetime,
    *,
    app_package: str = APP,
    segundos: int | None = None,
    occurred_at: datetime | None = None,
    identificador: uuid.UUID | None = None,
) -> uuid.UUID:
    identificador = identificador or uuid.uuid4()
    duracion = int((fin - inicio).total_seconds())
    run(
        """INSERT INTO evento_uso (evento_uso_id, usuario_id, paquete_app, inicio_sesion, fin_sesion,
               fecha_ocurrencia, segundos_uso, aperturas, version_configuracion)
           VALUES (:id, :usuario, :app, :inicio, :fin, :ocurrencia, :segundos, 1, 1)""",
        id=identificador,
        usuario=usuario,
        app=app_package,
        inicio=inicio,
        fin=fin,
        ocurrencia=occurred_at or fin,
        segundos=duracion if segundos is None else segundos,
    )
    return identificador


def insertar_uso(usuario, offset: int, segundos: int, *, app_package: str = APP, zona: str = "UTC", reinicio=time(0, 0)):
    inicio = dia(offset, zona=zona, reinicio=reinicio).starts_at + timedelta(hours=10)
    return insertar_sesion(
        usuario, inicio, inicio + timedelta(seconds=segundos),
        app_package=app_package, segundos=segundos,
    )


def insertar_cobertura(
    usuario,
    inicio: datetime,
    fin: datetime,
    *,
    app_package: str = APP,
    estado: str = "AVAILABLE",
    identificador: uuid.UUID | None = None,
) -> uuid.UUID:
    identificador = identificador or uuid.uuid4()
    run(
        """INSERT INTO evento_cobertura (evento_cobertura_id, usuario_id, paquete_app, inicio_intervalo,
               fin_intervalo, estado_monitoreo, version_configuracion, fecha_ocurrencia)
           VALUES (:id, :usuario, :app, :inicio, :fin, :estado, 1, :fin)""",
        id=identificador,
        usuario=usuario,
        app=app_package,
        inicio=inicio,
        fin=fin,
        estado=estado,
    )
    return identificador


def cubrir_dia(usuario, offset: int, *, app_package: str = APP, estado: str = "AVAILABLE", **kwargs):
    ventana = dia(offset, **kwargs)
    return insertar_cobertura(usuario, ventana.starts_at, ventana.ends_at, app_package=app_package, estado=estado)


def observar_dia(usuario, offset: int, segundos: int, *, app_package: str = APP, **kwargs):
    cubrir_dia(usuario, offset, app_package=app_package, **kwargs)
    insertar_uso(usuario, offset, segundos, app_package=app_package, **kwargs)


def consultar(client, params=None):
    respuesta = client.get(URL, params=params or {})
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()["data"]


def filas_por_app(data: dict) -> dict[str, dict]:
    return {fila["app_package"]: fila for fila in data["apps"]}


def test_redondeo_de_centesimos_empate_al_par_y_marcador_cero():
    assert redondear_a_centesimos(Fraction(1, 8)) == Decimal("0.12")
    assert redondear_a_centesimos(Fraction(3, 8)) == Decimal("0.38")
    assert redondear_a_centesimos(Fraction(5, 8)) == Decimal("0.62")
    assert redondear_a_centesimos(Fraction(875, 1000)) == Decimal("0.88")
    assert promedio_diario(Fraction(0), 0) == Decimal(0)


def test_cobertura_del_dia_requiere_union_continua_sin_unavailable():
    from app.modules.usage.domain.entities import CoverageEvent

    inicio = AHORA - timedelta(days=1)
    fin = AHORA
    ventana = DiaVentana(inicio, fin)
    evento_base = dict(
        event_id=uuid.uuid4(), user_id=uuid.uuid4(), app_package=APP, monitoring="AVAILABLE",
        reason=None, config_version=1, occurred_at=fin,
    )
    completa = CoverageEvent(interval_start=inicio, interval_end=fin, **evento_base)
    hueco = [
        CoverageEvent(interval_start=inicio, interval_end=inicio + timedelta(hours=12), **evento_base),
        CoverageEvent(interval_start=inicio + timedelta(hours=12, seconds=1), interval_end=fin, **evento_base),
    ]
    contigua = [
        CoverageEvent(interval_start=inicio, interval_end=inicio + timedelta(hours=12), **evento_base),
        CoverageEvent(interval_start=inicio + timedelta(hours=12), interval_end=fin, **evento_base),
    ]
    interrumpida = [
        completa,
        CoverageEvent(
            interval_start=inicio + timedelta(hours=1), interval_end=inicio + timedelta(hours=2),
            **{**evento_base, "event_id": uuid.uuid4(), "monitoring": "UNAVAILABLE"},
        ),
    ]
    assert cobertura_del_dia(ventana, [completa])
    assert not cobertura_del_dia(ventana, hueco)
    assert cobertura_del_dia(ventana, contigua)
    assert not cobertura_del_dia(ventana, interrumpida)
    assert not cobertura_del_dia(ventana, [])


def test_promedios_semanales_devuelve_ventana_utc_y_ordena_por_promedio_y_paquete(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    for offset in range(1, 8):
        observar_dia(user_id, offset, 1000, app_package="com.app.alfa")
        observar_dia(user_id, offset, 1000, app_package="com.app.gamma")
        observar_dia(user_id, offset, 500, app_package="com.app.beta")
    # El día actual y el octavo día quedan fuera de la ventana.
    observar_dia(user_id, 0, 50000, app_package="com.app.alfa")
    observar_dia(user_id, 8, 50000, app_package="com.app.alfa")

    data = consultar(client)

    assert data == {
        "from": utc_text(dia(7).starts_at),
        "to": utc_text(dia(0).starts_at),
        "apps": [
            {"app_package": "com.app.alfa", "average_daily_seconds": 1000, "observed_days": 7, "coverage": "COMPLETE"},
            {"app_package": "com.app.gamma", "average_daily_seconds": 1000, "observed_days": 7, "coverage": "COMPLETE"},
            {"app_package": "com.app.beta", "average_daily_seconds": 500, "observed_days": 7, "coverage": "COMPLETE"},
        ],
    }
    assert all(set(fila) == {"app_package", "average_daily_seconds", "observed_days", "coverage"} for fila in data["apps"])


def test_dia_observado_sin_uso_aporta_cero_y_sin_cobertura_es_unknown(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    cubrir_dia(user_id, 1, app_package="com.app.sin_uso")
    insertar_uso(user_id, 1, 900, app_package="com.app.sin_cobertura")

    data = consultar(client)

    filas = filas_por_app(data)
    assert filas == {
        "com.app.sin_uso": {
            "app_package": "com.app.sin_uso", "average_daily_seconds": 0,
            "observed_days": 1, "coverage": "PARTIAL",
        },
        "com.app.sin_cobertura": {
            "app_package": "com.app.sin_cobertura", "average_daily_seconds": 0,
            "observed_days": 0, "coverage": "UNKNOWN",
        },
    }
    assert [fila["app_package"] for fila in data["apps"]] == ["com.app.sin_cobertura", "com.app.sin_uso"]


def test_cobertura_parcial_unavailable_y_huecos_no_promedian(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    app_parcial = "com.app.parcial"
    observar_dia(user_id, 1, 1000, app_package=app_parcial)

    cubrir_dia(user_id, 2, app_package=app_parcial)
    insertar_cobertura(
        user_id, dia(2).starts_at + timedelta(hours=2), dia(2).starts_at + timedelta(hours=3),
        app_package=app_parcial, estado="UNAVAILABLE",
    )
    insertar_uso(user_id, 2, 500, app_package=app_parcial)

    insertar_cobertura(
        user_id, dia(3).starts_at, dia(3).starts_at + timedelta(hours=12), app_package=app_parcial,
    )
    insertar_uso(user_id, 3, 2000, app_package=app_parcial)

    insertar_uso(user_id, 4, 3000, app_package=app_parcial)

    # Día 5: dos intervalos AVAILABLE contiguos cubren el día completo.
    insertar_cobertura(
        user_id, dia(5).starts_at, dia(5).starts_at + timedelta(hours=12), app_package=app_parcial,
    )
    insertar_cobertura(
        user_id, dia(5).starts_at + timedelta(hours=12), dia(5).ends_at, app_package=app_parcial,
    )
    insertar_uso(user_id, 5, 300, app_package=app_parcial)

    # Día 6: intervalos AVAILABLE solapados también cubren el día completo.
    insertar_cobertura(
        user_id, dia(6).starts_at, dia(6).starts_at + timedelta(hours=18), app_package=app_parcial,
    )
    insertar_cobertura(
        user_id, dia(6).starts_at + timedelta(hours=6), dia(6).ends_at, app_package=app_parcial,
    )
    insertar_uso(user_id, 6, 300, app_package=app_parcial)

    fila = filas_por_app(consultar(client))[app_parcial]

    assert fila["observed_days"] == 3
    assert fila["coverage"] == "PARTIAL"
    # (1000 + 300 + 300) / 3 = 533.333... -> 533.33
    assert fila["average_daily_seconds"] == 533.33


def test_siete_dias_observados_dan_complete_y_seis_dan_partial(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    for offset in range(1, 8):
        observar_dia(user_id, offset, 100, app_package="com.app.completa")
        if offset != 7:
            observar_dia(user_id, offset, 100, app_package="com.app.seis")
    insertar_uso(user_id, 7, 500, app_package="com.app.seis")

    filas = filas_por_app(consultar(client))

    assert filas["com.app.completa"] == {
        "app_package": "com.app.completa", "average_daily_seconds": 100,
        "observed_days": 7, "coverage": "COMPLETE",
    }
    assert filas["com.app.seis"] == {
        "app_package": "com.app.seis", "average_daily_seconds": 100,
        "observed_days": 6, "coverage": "PARTIAL",
    }


def test_media_se_redondea_al_centesimo_con_empate_al_par(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    for app, solapamiento in (("com.app.mitad_par", 100), ("com.app.mitad_impar", 300)):
        cubrir_dia(user_id, 1, app_package=app)
        inicio = dia(1).starts_at - timedelta(seconds=800 - solapamiento)
        fin = dia(1).starts_at + timedelta(seconds=solapamiento)
        insertar_sesion(user_id, inicio, fin, app_package=app, segundos=1)

    filas = filas_por_app(consultar(client))

    # 1 s * (100/800) = 0.125 s -> 0.12 (par); 1 s * (300/800) = 0.375 s -> 0.38.
    assert filas["com.app.mitad_par"]["average_daily_seconds"] == 0.12
    assert filas["com.app.mitad_impar"]["average_daily_seconds"] == 0.38
    assert filas["com.app.mitad_par"]["observed_days"] == 1
    assert filas["com.app.mitad_impar"]["observed_days"] == 1


def test_uso_se_prorratea_por_dia_y_no_duplica_sesiones_solapadas(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    cubrir_dia(user_id, 1)
    cubrir_dia(user_id, 2)
    # Sesión de 24 h con 10 % de uso, repartida en 12 h por cada día observado.
    inicio = dia(2).starts_at + timedelta(hours=12)
    fin = dia(1).starts_at + timedelta(hours=12)
    insertar_sesion(user_id, inicio, fin, segundos=8640)
    fila = filas_por_app(consultar(client))[APP]
    assert fila["observed_days"] == 2
    assert fila["average_daily_seconds"] == 4320

    # Dos sesiones completas solapadas dentro de un día no duplican el tiempo ocupado.
    app_solapada = "com.app.solapada"
    cubrir_dia(user_id, 1, app_package=app_solapada)
    inicio_dia = dia(1).starts_at + timedelta(hours=10)
    insertar_sesion(user_id, inicio_dia, inicio_dia + timedelta(seconds=40), app_package=app_solapada, segundos=40)
    insertar_sesion(user_id, inicio_dia + timedelta(seconds=20), inicio_dia + timedelta(seconds=60),
                    app_package=app_solapada, segundos=40)
    fila_solapada = filas_por_app(consultar(client))[app_solapada]
    assert fila_solapada["observed_days"] == 1
    assert fila_solapada["average_daily_seconds"] == 60


def test_sesiones_con_uso_cero_o_duracion_cero(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    cubrir_dia(user_id, 1, app_package="com.app.cero_uso")
    inicio = dia(1).starts_at + timedelta(hours=5)
    insertar_sesion(user_id, inicio, inicio + timedelta(seconds=60), app_package="com.app.cero_uso", segundos=0)
    insertar_sesion(
        user_id, dia(1).starts_at + timedelta(hours=6), dia(1).starts_at + timedelta(hours=6),
        app_package="com.app.duracion_cero", segundos=0,
    )

    filas = filas_por_app(consultar(client))

    assert set(filas) == {"com.app.cero_uso"}
    assert filas["com.app.cero_uso"] == {
        "app_package": "com.app.cero_uso", "average_daily_seconds": 0,
        "observed_days": 1, "coverage": "PARTIAL",
    }


def test_sesiones_que_cruzan_from_y_to_solo_aportan_su_parte(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    for offset in range(1, 8):
        cubrir_dia(user_id, offset)
    from_ = dia(7).starts_at
    to = dia(0).starts_at
    insertar_sesion(
        user_id, from_ - timedelta(seconds=100), from_ + timedelta(seconds=100), segundos=200,
    )
    insertar_sesion(
        user_id, to - timedelta(seconds=100), to + timedelta(seconds=100), segundos=200,
    )

    fila = filas_por_app(consultar(client))[APP]

    assert fila["observed_days"] == 7
    assert fila["coverage"] == "COMPLETE"
    # 100 s en el primer día + 100 s en el último; fuera de la ventana no aporta.
    # 200 / 7 = 28.5714... -> 28.57
    assert fila["average_daily_seconds"] == 28.57


def test_filtro_repetible_dedup_union_de_fuentes_y_sin_evidencia(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    observar_dia(user_id, 1, 100, app_package="com.app.uso")
    cubrir_dia(user_id, 2, app_package="com.app.cobertura")
    observar_dia(user_id, 1, 900, app_package="com.app.ajena")
    cubrir_dia(user_id, 1, app_package="android")
    insertar_uso(user_id, 1, 50, app_package="android")

    todas = filas_por_app(consultar(client))
    assert set(todas) == {"com.app.uso", "com.app.cobertura", "com.app.ajena", "android"}

    data = consultar(client, [
        ("app_package", "com.app.uso"),
        ("app_package", "com.app.uso"),
        ("app_package", "com.app.cobertura"),
    ])
    assert set(filas_por_app(data)) == {"com.app.uso", "com.app.cobertura"}
    assert [fila["app_package"] for fila in data["apps"]] == ["com.app.uso", "com.app.cobertura"]

    assert consultar(client, [("app_package", "com.app.solicitada")])["apps"] == []
    assert set(filas_por_app(consultar(client, [("app_package", "android")]))) == {"android"}


def test_aislamiento_entre_usuarios_con_el_mismo_paquete(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    observar_dia(user_id, 1, 100, app_package=APP)
    otro = create_user()
    configurar(otro)
    observar_dia(otro, 1, 9999, app_package=APP)

    fila = filas_por_app(consultar(client))[APP]
    assert fila["average_daily_seconds"] == 100
    assert fila["observed_days"] == 1
    assert filas_por_app(consultar(client_for(otro)))[APP]["average_daily_seconds"] == 9999


def test_get_solo_lectura_no_ejecuta_escrituras(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    observar_dia(user_id, 1, 100)
    sentencias: list[str] = []

    def registrar(conexion, cursor, sentencia, parametros, contexto, varios):
        sentencias.append(sentencia)

    event.listen(engine, "before_cursor_execute", registrar)
    try:
        assert filas_por_app(consultar(client))[APP]["average_daily_seconds"] == 100
    finally:
        event.remove(engine, "before_cursor_execute", registrar)

    assert sentencias and all(sql.lstrip().upper().startswith("SELECT ") for sql in sentencias)


def test_validacion_de_consulta_autenticacion_y_openapi(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    assert TestClient(app).get(URL).status_code == 401
    assert TestClient(app, headers={"Authorization": "Bearer invalido"}).get(URL).status_code == 401

    for parametros in ({"usuario_id": "otro"}, {"desde": "2026-10-01T00:00:00Z"}):
        respuesta = client.get(URL, params=parametros)
        assert respuesta.status_code == 422
        assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"

    for invalido in ("", "com app", "...", "com..app", "com.example\n", "a" * 256, "com.example-app"):
        respuesta = client.get(URL, params={"app_package": invalido})
        assert respuesta.status_code == 400
        assert respuesta.json()["error"]["code"] == "INVALID_QUERY"
        assert respuesta.json()["error"]["message"] == "Los parámetros de consulta no son válidos"

    for valido in ("android", "com.app.ejemplo", "com.example.app_2"):
        respuesta = client.get(URL, params=[("app_package", valido), ("app_package", valido)])
        assert respuesta.status_code == 200
        assert respuesta.json()["data"]["apps"] == []

    openapi = client.get("/openapi.json").json()
    metodo = openapi["paths"]["/api/v1/usage/weekly-averages"]["get"]
    assert set(metodo["responses"]) == {"200", "400", "401", "422", "500"}
    assert metodo["security"] == [{"HTTPBearer": []}]
    parametros = {param["name"]: param for param in metodo["parameters"]}
    assert "app_package" in parametros
    assert parametros["app_package"]["in"] == "query"
    assert not parametros["app_package"]["required"]
    assert parametros["app_package"]["schema"]["type"] == "array"
    assert parametros["app_package"]["schema"]["items"]["type"] == "string"
    esquemas = openapi["components"]["schemas"]
    respuesta = metodo["responses"]["200"]["content"]["application/json"]["schema"]
    assert respuesta["$ref"].endswith("/PromediosSemanalesResponse")
    data = esquemas["PromediosSemanalesDataOut"]
    assert set(data["required"]) == {"from", "to", "apps"}
    assert {"from", "to", "apps"} <= set(data["properties"])
    app_esquema = esquemas["PromedioAplicacionOut"]
    assert set(app_esquema["required"]) == {
        "app_package", "average_daily_seconds", "observed_days", "coverage",
    }
    assert app_esquema["properties"]["average_daily_seconds"]["type"] == "number"
    assert app_esquema["properties"]["observed_days"]["type"] == "integer"
    assert app_esquema["properties"]["coverage"]["enum"] == ["COMPLETE", "PARTIAL", "UNKNOWN"]
    for codigo in ("400", "401", "422", "500"):
        modelo = metodo["responses"][codigo]["content"]["application/json"]["schema"]
        assert "ErrorResponse" in modelo["$ref"]


def test_integracion_http_con_ingesta_25_y_cobertura_53(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    cubrir = "/api/v1/usage-coverage/events"
    lote = "/api/v1/usage-events/batch"

    def cuerpo_cobertura(ventana, event_id=None):
        return {
            "event_id": str(event_id or uuid.uuid4()),
            "occurred_at": utc_text(ventana.ends_at),
            "interval_start": utc_text(ventana.starts_at),
            "interval_end": utc_text(ventana.ends_at),
            "app_package": APP,
            "monitoring": "AVAILABLE",
            "config_version": 1,
        }

    def cuerpo_uso(ventana, event_id=None, segundos=100):
        inicio = ventana.starts_at + timedelta(hours=10)
        fin = inicio + timedelta(seconds=segundos)
        return {
            "event_id": str(event_id or uuid.uuid4()),
            "occurred_at": utc_text(fin),
            "session_started_at": utc_text(inicio),
            "session_ended_at": utc_text(fin),
            "app_package": APP,
            "usage_seconds": segundos,
            "openings": 1,
            "config_version": 1,
        }

    cobertura_dia1 = cuerpo_cobertura(dia(1))
    primera = client.post(cubrir, json=cobertura_dia1)
    assert primera.status_code == 200
    assert primera.json()["data"]["status"] == "ACCEPTED"
    reintento = client.post(cubrir, json=cobertura_dia1)
    assert reintento.json()["data"]["status"] == "DUPLICATE"
    conflicto = client.post(cubrir, json={**cobertura_dia1, "monitoring": "UNAVAILABLE"})
    assert conflicto.status_code == 409

    evento1 = cuerpo_uso(dia(1), segundos=100)
    lote1 = client.post(lote, json={"events": [evento1]})
    assert lote1.status_code == 200
    assert lote1.json()["data"]["results"][0]["status"] == "ACCEPTED"
    assert client.post(lote, json={"events": [evento1]}).json()["data"]["results"][0]["status"] == "DUPLICATE"
    rechazado = cuerpo_uso(dia(1), segundos=60) | {"usage_seconds": 61}
    lote_rechazo = client.post(lote, json={"events": [rechazado]})
    assert lote_rechazo.json()["data"]["results"][0]["status"] == "REJECTED"

    fila = filas_por_app(consultar(client))[APP]
    assert fila == {
        "app_package": APP, "average_daily_seconds": 100,
        "observed_days": 1, "coverage": "PARTIAL",
    }

    # Sesión tardía: se recibe después, pero su intervalo original pertenece al día observado.
    cobertura_dia2 = cuerpo_cobertura(dia(2))
    assert client.post(cubrir, json=cobertura_dia2).json()["data"]["status"] == "ACCEPTED"
    tardio = cuerpo_uso(dia(2), segundos=200)
    assert client.post(lote, json={"events": [tardio]}).json()["data"]["results"][0]["status"] == "ACCEPTED"
    fila_tardia = filas_por_app(consultar(client))[APP]
    assert fila_tardia["observed_days"] == 2
    assert fila_tardia["average_daily_seconds"] == 150
    assert client.post(lote, json={"events": [tardio]}).json()["data"]["results"][0]["status"] == "DUPLICATE"
    assert filas_por_app(consultar(client))[APP]["average_daily_seconds"] == 150

    # Evento fuera de la ventana (día actual y octavo día) no altera el promedio.
    actual = cuerpo_uso(dia(0), segundos=500)
    lejano = cuerpo_uso(dia(8), segundos=500)
    assert all(
        r["status"] == "ACCEPTED"
        for r in client.post(lote, json={"events": [actual, lejano]}).json()["data"]["results"]
    )
    assert filas_por_app(consultar(client))[APP]["average_daily_seconds"] == 150


def test_hora_de_reinicio_cambia_ventana_y_evento_antes_del_reinicio_pertenece_al_dia_anterior(monkeypatch, client, user_id):
    configurar(user_id, reinicio="04:00")
    fijar_reloj(monkeypatch)
    dia_anterior = dia(1, reinicio=time(4, 0))
    cubrir_dia(user_id, 1, reinicio=time(4, 0))
    # 02:00 UTC del día calendario siguiente aún pertenece al día lógico anterior (reinicio 04:00).
    insertar_sesion(
        user_id,
        dia_anterior.ends_at - timedelta(hours=2),
        dia_anterior.ends_at - timedelta(hours=1),
        segundos=3600,
    )
    # Después del reinicio ya es el día en curso y queda fuera.
    cubrir_dia(user_id, 0, reinicio=time(4, 0))
    insertar_uso(user_id, 0, 9999, reinicio=time(4, 0))

    data = consultar(client)

    assert data["from"] == utc_text(dia(7, reinicio=time(4, 0)).starts_at)
    assert data["to"] == utc_text(dia(0, reinicio=time(4, 0)).starts_at)
    assert filas_por_app(data)[APP] == {
        "app_package": APP, "average_daily_seconds": 3600,
        "observed_days": 1, "coverage": "PARTIAL",
    }


@pytest.mark.parametrize(("momento", "to_esperado"), [
    (datetime(2026, 10, 15, 3, 59, 59, tzinfo=UTC), datetime(2026, 10, 14, 4, 0, tzinfo=UTC)),
    (datetime(2026, 10, 15, 4, 0, 0, tzinfo=UTC), datetime(2026, 10, 15, 4, 0, tzinfo=UTC)),
    (datetime(2026, 10, 15, 4, 0, 1, tzinfo=UTC), datetime(2026, 10, 15, 4, 0, tzinfo=UTC)),
])
def test_corte_justo_antes_en_y_despues_del_reinicio(monkeypatch, client, user_id, momento, to_esperado):
    configurar(user_id, reinicio="04:00")
    fijar_reloj(monkeypatch, momento)

    data = consultar(client)

    assert data["to"] == utc_text(to_esperado)
    assert data["from"] == utc_text(dia_logico_de_fecha(
        (to_esperado.astimezone(UTC)).date() - timedelta(days=7), "UTC", time(4, 0),
    ).starts_at)


@pytest.mark.parametrize(("ahora", "duracion_esperada"), [
    (datetime(2026, 9, 10, 12, 0, tzinfo=UTC), timedelta(hours=23)),
    (datetime(2026, 4, 9, 12, 0, tzinfo=UTC), timedelta(hours=25)),
])
def test_dst_de_23_y_25_horas_con_zonas_y_reinicios(monkeypatch, client, user_id, ahora, duracion_esperada):
    configurar(user_id, zona="America/Santiago", reinicio=None)
    fijar_reloj(monkeypatch, ahora)
    hoy = calcular_dia_logico(ahora, "America/Santiago", time(0, 0))
    dias = [
        dia_logico_de_fecha(hoy.logical_day - timedelta(days=offset), "America/Santiago", time(0, 0))
        for offset in range(1, 8)
    ]
    duraciones = [d.ends_at - d.starts_at for d in dias]
    assert duracion_esperada in duraciones
    data = consultar(client)
    assert data["from"] == utc_text(dias[-1].starts_at)
    assert data["to"] == utc_text(hoy.starts_at)


@pytest.mark.parametrize(("ahora", "duracion_esperada"), [
    (datetime(2026, 9, 10, 12, 0, tzinfo=UTC), timedelta(hours=23)),
    (datetime(2026, 4, 9, 12, 0, tzinfo=UTC), timedelta(hours=25)),
])
def test_dst_dia_irregular_se_observa_con_intervalo_completo(
    monkeypatch, client, user_id, ahora, duracion_esperada,
):
    configurar(user_id, zona="America/Santiago", reinicio=None)
    fijar_reloj(monkeypatch, ahora)
    hoy = calcular_dia_logico(ahora, "America/Santiago", time(0, 0))
    dias = [
        dia_logico_de_fecha(hoy.logical_day - timedelta(days=offset), "America/Santiago", time(0, 0))
        for offset in range(1, 8)
    ]
    irregular = next(d for d in dias if d.ends_at - d.starts_at == duracion_esperada)
    insertar_cobertura(user_id, irregular.starts_at, irregular.ends_at)
    insertar_sesion(
        user_id, irregular.starts_at + timedelta(hours=1),
        irregular.starts_at + timedelta(hours=1, seconds=200),
        segundos=200,
    )

    fila = filas_por_app(consultar(client))[APP]
    assert fila == {
        "app_package": APP, "average_daily_seconds": 200,
        "observed_days": 1, "coverage": "PARTIAL",
    }


def test_configuracion_pendiente_vigente_desde_su_frontera_y_futura(monkeypatch, client, user_id):
    configurar(user_id, zona="UTC", reinicio="00:00")
    fijar_reloj(monkeypatch)
    # Pendiente futura: no debe alterar la ventana actual.
    run(
        """INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
           VALUES (:usuario, 'Europe/Madrid', :desde)""",
        usuario=user_id,
        desde=AHORA + timedelta(days=2),
    )
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:usuario, 60, '04:00', true, 2, :desde)""",
        usuario=user_id,
        desde=AHORA + timedelta(days=2),
    )
    run(
        "INSERT INTO limite_diario_pendiente_app VALUES (:usuario, :app)",
        usuario=user_id,
        app=APP,
    )
    data_futura = consultar(client)
    assert data_futura["from"] == utc_text(dia(7, zona="UTC", reinicio=time(0, 0)).starts_at)
    assert data_futura["to"] == utc_text(dia(0, zona="UTC", reinicio=time(0, 0)).starts_at)

    # Pendiente ya vigente antes de la ventana: rige con su nueva zona y reinicio.
    run("DELETE FROM configuracion_pendiente WHERE usuario_id = :usuario", usuario=user_id)
    run("DELETE FROM limite_diario_pendiente WHERE usuario_id = :usuario", usuario=user_id)
    frontera = AHORA - timedelta(days=10)
    run(
        """INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
           VALUES (:usuario, 'Europe/Madrid', :desde)""",
        usuario=user_id,
        desde=frontera,
    )
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:usuario, 60, '04:00', true, 2, :desde)""",
        usuario=user_id,
        desde=frontera,
    )
    run(
        "INSERT INTO limite_diario_pendiente_app VALUES (:usuario, :app)",
        usuario=user_id,
        app=APP,
    )
    data_vigente = consultar(client)
    esperado_hoy = calcular_dia_logico(AHORA, "Europe/Madrid", time(4, 0))
    dias = [
        dia_logico_de_fecha(esperado_hoy.logical_day - timedelta(days=offset), "Europe/Madrid", time(4, 0))
        for offset in range(1, 8)
    ]
    assert data_vigente["from"] == utc_text(dias[-1].starts_at)
    assert data_vigente["to"] == utc_text(esperado_hoy.starts_at)


def test_primer_limite_guardado_a_mitad_de_dia_con_reinicio_no_medianoche(monkeypatch, client, user_id):
    ahora = datetime(2026, 10, 15, 12, 0, tzinfo=UTC)
    fijar_reloj(monkeypatch, ahora)
    run(
        """INSERT INTO configuracion (usuario_id, zona_horaria, fecha_actualizacion)
           VALUES (:usuario, 'UTC', '2026-01-01T00:00:00Z')""",
        usuario=user_id,
    )
    run("INSERT INTO version_configuracion_usuario (usuario_id) VALUES (:usuario)", usuario=user_id)
    run(
        """INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio, fecha_actualizacion)
           VALUES (:usuario, 60, '04:00', '2026-10-08T15:00:00Z')""",
        usuario=user_id,
    )
    extremos = [
        (datetime(2026, 10, 7, 0, tzinfo=UTC), datetime(2026, 10, 8, 0, tzinfo=UTC)),
        *[
            (
                datetime(2026, 10, dia, 4, tzinfo=UTC),
                datetime(2026, 10, dia + 1, 4, tzinfo=UTC),
            )
            for dia in range(9, 15)
        ],
    ]
    for inicio, fin in extremos:
        insertar_cobertura(user_id, inicio, fin, app_package="com.app.auditada")
        insertar_sesion(
            user_id, inicio + timedelta(hours=1), inicio + timedelta(hours=1, seconds=100),
            app_package="com.app.auditada", segundos=100,
        )

    # Uso adicional en el tramo incompleto entre el día completo anterior y el siguiente:
    # no puede alterar el promedio ni incorporar paquetes sin evidencia en días completos.
    insertar_sesion(
        user_id, datetime(2026, 10, 8, 10, tzinfo=UTC),
        datetime(2026, 10, 8, 10, 10, tzinfo=UTC),
        app_package="com.app.auditada", segundos=600,
    )
    for paquete in ("com.app.hueco", "com.app.solo_cobertura_hueco"):
        insertar_cobertura(
            user_id, datetime(2026, 10, 8, 0, tzinfo=UTC),
            datetime(2026, 10, 9, 4, tzinfo=UTC), app_package=paquete,
        )
    insertar_sesion(
        user_id, datetime(2026, 10, 8, 8, tzinfo=UTC),
        datetime(2026, 10, 8, 8, 5, tzinfo=UTC),
        app_package="com.app.hueco", segundos=300,
    )
    insertar_sesion(
        user_id, datetime(2026, 10, 8, 9, tzinfo=UTC),
        datetime(2026, 10, 8, 9, 5, tzinfo=UTC),
        app_package="com.app.solo_uso_hueco", segundos=300,
    )

    data = consultar(client)

    assert data == {
        "from": "2026-10-07T00:00:00Z",
        "to": "2026-10-15T04:00:00Z",
        "apps": [{
            "app_package": "com.app.auditada",
            "average_daily_seconds": 100,
            "observed_days": 7,
            "coverage": "COMPLETE",
        }],
    }


def test_cambios_pendientes_de_zona_y_reinicio_dentro_de_la_ventana(monkeypatch, client, user_id):
    ahora = datetime(2026, 10, 15, 12, 0, tzinfo=UTC)
    fijar_reloj(monkeypatch, ahora)
    configurar(user_id, zona="UTC", reinicio="00:00")
    frontera = datetime(2026, 10, 10, 0, tzinfo=UTC)
    run(
        """INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
           VALUES (:usuario, 'Europe/Madrid', :desde)""",
        usuario=user_id,
        desde=frontera,
    )
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:usuario, 60, '04:00', true, 2, :desde)""",
        usuario=user_id,
        desde=frontera,
    )
    run(
        "INSERT INTO limite_diario_pendiente_app VALUES (:usuario, :app)",
        usuario=user_id,
        app=APP,
    )
    antiguo = (datetime(2026, 10, 8, 0, tzinfo=UTC), datetime(2026, 10, 9, 0, tzinfo=UTC))
    antiguo_2 = (datetime(2026, 10, 9, 0, tzinfo=UTC), datetime(2026, 10, 10, 0, tzinfo=UTC))
    nuevo = (datetime(2026, 10, 10, 2, tzinfo=UTC), datetime(2026, 10, 11, 2, tzinfo=UTC))
    nuevo_5 = (datetime(2026, 10, 14, 2, tzinfo=UTC), datetime(2026, 10, 15, 2, tzinfo=UTC))

    for paquete, inicio, fin, segundos in (
        ("com.app.antigua", antiguo[0], antiguo[1], 100),
        ("com.app.nueva", nuevo[0], nuevo[1], 300),
    ):
        insertar_cobertura(user_id, inicio, fin, app_package=paquete)
        insertar_sesion(
            user_id, inicio + timedelta(hours=1), inicio + timedelta(hours=1, seconds=segundos),
            app_package=paquete, segundos=segundos,
        )
    for inicio, fin, segundos in ((antiguo_2[0], antiguo_2[1], 100), (nuevo_5[0], nuevo_5[1], 300)):
        insertar_cobertura(user_id, inicio, fin, app_package="com.app.mixta")
        insertar_sesion(
            user_id, inicio + timedelta(hours=1), inicio + timedelta(hours=1, seconds=segundos),
            app_package="com.app.mixta", segundos=segundos,
        )
    # Tramo incompleto de dos horas entre el último día completo antiguo y el primero nuevo.
    for paquete in ("com.app.hueco", "com.app.solo_cobertura_hueco"):
        insertar_cobertura(
            user_id, datetime(2026, 10, 10, 0, tzinfo=UTC),
            datetime(2026, 10, 10, 2, tzinfo=UTC), app_package=paquete,
        )
    insertar_sesion(
        user_id, datetime(2026, 10, 10, 0, 30, tzinfo=UTC),
        datetime(2026, 10, 10, 0, 40, tzinfo=UTC),
        app_package="com.app.hueco", segundos=600,
    )
    insertar_sesion(
        user_id, datetime(2026, 10, 10, 1, tzinfo=UTC),
        datetime(2026, 10, 10, 1, 5, tzinfo=UTC),
        app_package="com.app.solo_uso_hueco", segundos=300,
    )

    data = consultar(client)

    assert data == {
        "from": "2026-10-08T00:00:00Z",
        "to": "2026-10-15T02:00:00Z",
        "apps": [
            {
                "app_package": "com.app.nueva", "average_daily_seconds": 300,
                "observed_days": 1, "coverage": "PARTIAL",
            },
            {
                "app_package": "com.app.mixta", "average_daily_seconds": 200,
                "observed_days": 2, "coverage": "PARTIAL",
            },
            {
                "app_package": "com.app.antigua", "average_daily_seconds": 100,
                "observed_days": 1, "coverage": "PARTIAL",
            },
        ],
    }


def test_historial_irrecuperable_responde_500_con_motivo_operativo(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    observar_dia(user_id, 1, 100)
    run(
        "UPDATE configuracion SET zona_vigente_desde = :desde WHERE usuario_id = :usuario",
        usuario=user_id,
        desde=dia(3).starts_at,
    )
    filas_antes = []
    with engine.connect() as conexion:
        filas_antes = conexion.execute(text("SELECT evento_uso_id FROM evento_uso ORDER BY evento_uso_id")).all()

    registros = []

    def registrar(mensaje, *args, **kwargs):
        registros.append((mensaje, args, kwargs))

    monkeypatch.setattr(modulo_promedios.logger, "error", registrar)
    respuesta = client.get(URL)

    assert respuesta.status_code == 500
    assert respuesta.json() == {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Error interno del servidor",
            "details": [],
            "request_id": respuesta.json()["error"]["request_id"],
        }
    }
    assert "from" not in respuesta.json() and "data" not in respuesta.json()
    assert registros == [(
        "Ventana semanal no verificable", (),
        {"extra": {"motivo_operativo": "fronteras_historicas_no_verificables"}},
    )]
    texto_registro = repr(registros)
    assert str(user_id) not in texto_registro
    assert "2026-10" not in texto_registro
    with engine.connect() as conexion:
        filas_despues = conexion.execute(
            text("SELECT evento_uso_id FROM evento_uso ORDER BY evento_uso_id")
        ).all()
    assert filas_despues == filas_antes


def test_historial_irrecuperable_por_marca_de_limite(monkeypatch, client, user_id):
    configurar(user_id)
    fijar_reloj(monkeypatch)
    run(
        "UPDATE limite_diario SET configuracion_vigente_desde = :desde WHERE usuario_id = :usuario",
        usuario=user_id,
        desde=dia(3).starts_at,
    )

    respuesta = client.get(URL)

    assert respuesta.status_code == 500
    assert respuesta.json()["error"]["code"] == "INTERNAL_ERROR"
    assert list(respuesta.json()) == ["error"]


def test_reloj_inyectable_se_lee_una_sola_vez():
    class RepositorioVacio:
        def configuracion(self, usuario_id):
            return None, None, None

        def sesiones(self, usuario_id, paquetes, desde, hasta):
            return []

        def coberturas(self, usuario_id, paquetes, desde, hasta):
            return []

    lecturas = []

    def reloj():
        lecturas.append(AHORA)
        return AHORA

    servicio = PromediosSemanales(RepositorioVacio(), now=reloj)
    data = servicio.calcular(uuid.uuid4(), None)
    assert data.apps == ()
    assert len(lecturas) == 1
