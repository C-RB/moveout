import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier, Lock

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from conftest import app, client_for, create_context, create_exercise, create_rule, create_user, run
from app.modules.accounts.infrastructure.repositories import SqlConfigurationRepository
from app.modules.contexts.application.context_service import ContextService
from app.modules.sync.api.dependencies import get_sync_service
from app.shared.database import engine, get_session

URL = "/api/v1/me/sync-state"


@pytest.fixture
def user_id():
    usuario = create_user()
    run("INSERT INTO configuracion (usuario_id, zona_horaria) VALUES (:user, 'America/Santiago')", user=usuario)
    run("INSERT INTO version_configuracion_usuario (usuario_id) VALUES (:user)", user=usuario)
    return usuario


def test_sin_datos_entrega_una_instantanea_con_valores_por_defecto(client, user_id):
    before = datetime.now(timezone.utc)

    response = client.get(URL)

    assert response.status_code == 200
    data = response.json()["data"]
    assert set(data) == {
        "settings", "daily_limit", "contexts", "active_context", "rules", "rules_state",
        "exercise_preferences", "config_version", "server_time", "day",
    }
    assert data["settings"]["intervention_level"] == "SUAVE"
    assert data["settings"]["time_zone"] == "America/Santiago"
    assert data["settings"]["pending"] is None
    assert (data["daily_limit"]["version"], data["daily_limit"]["app_packages"]) == (0, [])
    assert (data["contexts"], data["rules"], data["exercise_preferences"]) == ([], [], [])
    assert data["active_context"] == {"context_id": None, "source": None, "occurred_at": None}
    assert data["config_version"] == 1
    server_time = datetime.fromisoformat(data["server_time"].replace("Z", "+00:00"))
    assert before - timedelta(seconds=1) <= server_time <= datetime.now(timezone.utc)
    assert data["day"] == data["rules_state"]["day"]


def test_sincroniza_preferencias_pendientes_y_aplica_zona_vencida(client, user_id):
    respuesta = client.patch(
        "/api/v1/me/settings", headers={"If-Match": '"1"'}, json={"time_zone": "Europe/Madrid"},
    )
    assert respuesta.status_code == 200
    pendiente = client.get(URL).json()["data"]
    assert pendiente["settings"] == respuesta.json()["data"]
    assert pendiente["settings"]["version"] == 2
    assert pendiente["config_version"] == 1

    run("UPDATE configuracion_pendiente SET vigente_desde = now() - interval '1 minute' WHERE usuario_id = :user", user=user_id)
    aplicado = client.get(URL).json()["data"]
    assert aplicado["settings"]["time_zone"] == "Europe/Madrid"
    assert aplicado["settings"]["pending"] is None
    assert aplicado["settings"]["version"] == 3
    assert aplicado["day"]["time_zone"] == "Europe/Madrid"
    assert aplicado["config_version"] == 2


def test_reune_la_configuracion_de_cada_modulo(client, user_id):
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base) VALUES (:user, 45)", user=user_id
    )
    context_id = create_context(user_id)
    enabled = create_rule(user_id)
    disabled = create_rule(user_id, enabled=False)
    create_rule(user_id, deleted=True)
    exercise_id = create_exercise("Cuello")
    client.put(
        f"/api/v1/me/exercise-preferences/{exercise_id}",
        json={"sets": 2, "active_seconds": None, "rest_seconds": 10, "allowed_context_ids": [], "excluded": False},
        headers={"If-Match": '"0"'},
    )

    data = client.get(URL).json()["data"]

    assert data["daily_limit"]["base_minutes"] == 45
    assert [context["id"] for context in data["contexts"]] == [str(context_id)]
    # rules trae toda la configuración; rules_state, solo lo que se evalúa hoy.
    assert {rule["id"] for rule in data["rules"]} == {str(enabled), str(disabled)}
    assert [rule["id"] for rule in data["rules_state"]["rules"]] == [str(enabled)]
    assert data["rules_state"]["base_minutes"] == 45
    assert [(p["exercise_id"], p["sets"], p["version"]) for p in data["exercise_preferences"]] == [
        (str(exercise_id), 2, 1)
    ]


def test_config_version_refleja_los_cambios_de_configuracion(client, user_id):
    first = client.get(URL).json()["data"]["config_version"]
    client.post(
        "/api/v1/rules",
        json={
            "operation_id": str(uuid.uuid4()), "type": "LONG_SESSION", "app_packages": ["com.app.ejemplo"],
            "enabled": True, "max_minutes": 30, "rest_minutes": 5,
        },
    )

    data = client.get(URL).json()["data"]

    assert data["config_version"] == first + 1
    assert len(data["rules"]) == 1


def test_incluye_todas_las_reglas_aunque_pasen_de_una_pagina(client, user_id):
    for _ in range(101):
        create_rule(user_id)

    assert len(client.get(URL).json()["data"]["rules"]) == 101


def test_no_mezcla_la_configuracion_de_otra_persona(client, user_id):
    other = create_user()
    create_rule(other)
    create_context(other)

    data = client.get(URL).json()["data"]

    assert (data["rules"], data["contexts"]) == ([], [])


def test_sin_token_responde_401():
    response = TestClient(app).get(URL)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"

    con_cursor = TestClient(app).get(URL, params={"cursor": "siguiente"})
    assert con_cursor.status_code == 401
    assert con_cursor.json()["error"]["code"] == "UNAUTHENTICATED"


def test_la_instantanea_no_ve_cambios_guardados_mientras_se_arma(client, user_id, monkeypatch):
    create_rule(user_id)
    original = ContextService.active_context

    def otra_peticion_guarda_un_cambio(self, user):
        # Se lee después de los contextos y antes de las reglas y config_version.
        create_rule(user_id)
        run("SELECT incrementar_configuracion(:user)", user=user_id)
        return original(self, user)

    monkeypatch.setattr(ContextService, "active_context", otra_peticion_guarda_un_cambio)

    data = client.get(URL).json()["data"]

    assert (len(data["rules"]), data["config_version"]) == (1, 1)
    monkeypatch.undo()
    after = client.get(URL).json()["data"]
    assert (len(after["rules"]), after["config_version"]) == (2, 2)


def test_aplica_el_limite_pendiente_vencido_antes_de_la_instantanea(client, user_id):
    run("INSERT INTO limite_diario (usuario_id, minutos_base) VALUES (:user, 60)", user=user_id)
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:user, 90, '00:00', true, 2, now() - interval '1 minute')""",
        user=user_id,
    )

    data = client.get(URL).json()["data"]

    # La instantánea ya incluye el cambio y la revisión que lo identifica.
    assert (data["daily_limit"]["base_minutes"], data["daily_limit"]["pending"]) == (90, None)
    assert data["rules_state"]["base_minutes"] == 90
    assert data["config_version"] == 2


def fijar_reloj(monkeypatch, ahora: datetime) -> None:
    def servicio_con_reloj(session: Session = Depends(get_session)):
        servicio = get_sync_service(session)
        servicio._now = lambda: ahora
        return servicio

    monkeypatch.setitem(app.dependency_overrides, get_sync_service, servicio_con_reloj)


def instante(data: dict) -> datetime:
    return datetime.fromisoformat(data["server_time"].replace("Z", "+00:00"))


def test_un_unico_instante_aplica_pendientes_y_construye_la_instantanea(client, user_id, monkeypatch):
    ahora_real = datetime.now(timezone.utc)
    vencimiento = ahora_real + timedelta(seconds=30)
    reloj = vencimiento + timedelta(seconds=1)
    fijar_reloj(monkeypatch, reloj)
    run("INSERT INTO limite_diario (usuario_id, minutos_base) VALUES (:user, 60)", user=user_id)
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:user, 90, '04:00', true, 2, :from)""",
        user=user_id,
        **{"from": vencimiento},
    )
    run(
        """INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
           VALUES (:user, 'Europe/Madrid', :from)""",
        user=user_id,
        **{"from": vencimiento},
    )

    response = client.get(URL)

    assert response.status_code == 200
    data = response.json()["data"]
    assert instante(data) == reloj
    assert data["settings"]["time_zone"] == "Europe/Madrid"
    assert data["settings"]["pending"] is None
    assert (data["daily_limit"]["base_minutes"], data["daily_limit"]["pending"]) == (90, None)
    assert data["rules_state"]["base_minutes"] == 90
    assert (data["day"]["time_zone"], data["day"]["reset_time"]) == ("Europe/Madrid", "04:00")
    assert data["day"] == data["rules_state"]["day"]
    assert data["config_version"] == 3
    assert data["day"]["starts_at"] <= data["server_time"] < data["day"]["ends_at"]


def test_no_aplica_pendientes_antes_de_su_vigencia(client, user_id, monkeypatch):
    momento = datetime(2026, 10, 9, 15, 0, tzinfo=timezone.utc)
    vencimiento = momento + timedelta(seconds=1)
    fijar_reloj(monkeypatch, momento)
    run("INSERT INTO limite_diario (usuario_id, minutos_base) VALUES (:user, 60)", user=user_id)
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:user, 90, '04:00', true, 2, :from)""",
        user=user_id,
        **{"from": vencimiento},
    )
    run(
        """INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
           VALUES (:user, 'Asia/Tokyo', :from)""",
        user=user_id,
        **{"from": vencimiento},
    )

    data = client.get(URL).json()["data"]

    assert instante(data) == momento
    assert data["settings"]["time_zone"] == "America/Santiago"
    assert data["settings"]["pending"]["time_zone"] == "Asia/Tokyo"
    assert data["daily_limit"]["base_minutes"] == 60
    assert data["daily_limit"]["pending"]["configuration"]["base_minutes"] == 90
    assert data["rules_state"]["base_minutes"] == 60
    assert (data["day"]["time_zone"], data["day"]["reset_time"]) == ("America/Santiago", "00:00")
    assert data["day"] == data["rules_state"]["day"]
    assert data["config_version"] == 1
    assert data["day"]["starts_at"] <= data["server_time"] < data["day"]["ends_at"]


def test_aplica_pendientes_simultaneas_cuando_el_instante_iguala_su_vigencia(client, user_id, monkeypatch):
    momento = datetime(2026, 10, 9, 15, 0, tzinfo=timezone.utc)
    fijar_reloj(monkeypatch, momento)
    run("INSERT INTO limite_diario (usuario_id, minutos_base) VALUES (:user, 60)", user=user_id)
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:user, 90, '04:00', false, 1, :from)""",
        user=user_id,
        **{"from": momento},
    )
    run(
        """INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
           VALUES (:user, 'Asia/Tokyo', :from)""",
        user=user_id,
        **{"from": momento},
    )

    data = client.get(URL).json()["data"]

    assert instante(data) == momento
    assert data["settings"]["time_zone"] == "Asia/Tokyo"
    assert data["settings"]["pending"] is None
    assert data["daily_limit"]["base_minutes"] == 90
    assert data["daily_limit"]["reset_time"] == "04:00"
    assert data["daily_limit"]["pending"] is None
    assert data["rules_state"]["base_minutes"] == 90
    assert (data["day"]["time_zone"], data["day"]["reset_time"]) == ("Asia/Tokyo", "04:00")
    assert data["day"] == data["rules_state"]["day"]
    assert data["config_version"] == 3
    assert data["day"]["starts_at"] <= data["server_time"] < data["day"]["ends_at"]


def test_rechaza_cursor_antes_de_construir_la_instantanea(client, user_id):
    run(
        """INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
           VALUES (:user, 'Europe/Madrid', now() - interval '1 minute')""",
        user=user_id,
    )

    for solicitud in (
        client.get(URL + "?cursor"),
        client.get(URL, params={"cursor": ""}),
        client.get(URL, params={"cursor": "siguiente"}),
    ):
        assert solicitud.status_code == 422
        assert solicitud.json()["error"]["code"] == "VALIDATION_ERROR"
        assert solicitud.json()["error"]["details"] == [
            {"field": "query.cursor", "issue": "extra_forbidden"}
        ]

    # La solicitud rechazada no leyó ni materializó pendientes ni avanzó la revisión.
    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT zona_horaria FROM configuracion WHERE usuario_id = :id"), {"id": user_id}
        ).scalar_one() == "America/Santiago"
        assert connection.execute(
            text("SELECT zona_horaria FROM configuracion_pendiente WHERE usuario_id = :id"),
            {"id": user_id},
        ).scalar_one() == "Europe/Madrid"
        assert connection.execute(
            text("SELECT version_configuracion FROM version_configuracion_usuario WHERE usuario_id = :id"),
            {"id": user_id},
        ).scalar_one() == 1
    assert client.get(URL, params={"otra": "clave"}).status_code == 200


def test_sin_configuracion_responde_500_sin_aplicar_pendientes():
    usuario = create_user()
    run("INSERT INTO limite_diario (usuario_id, minutos_base) VALUES (:user, 60)", user=usuario)
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:user, 90, '04:00', true, 2, now() - interval '1 minute')""",
        user=usuario,
    )
    run("INSERT INTO version_configuracion_usuario (usuario_id) VALUES (:user)", user=usuario)

    response = client_for(usuario).get(URL)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT minutos_base FROM limite_diario WHERE usuario_id = :id"), {"id": usuario}
        ).scalar_one() == 60
        assert connection.execute(
            text("SELECT count(*) FROM limite_diario_pendiente WHERE usuario_id = :id"), {"id": usuario}
        ).scalar_one() == 1
        assert connection.execute(
            text("SELECT version_configuracion FROM version_configuracion_usuario WHERE usuario_id = :id"),
            {"id": usuario},
        ).scalar_one() == 1


def test_incluye_todos_los_contextos_aunque_pasen_de_una_pagina(client, user_id):
    for _ in range(101):
        create_context(user_id)

    assert len(client.get(URL).json()["data"]["contexts"]) == 101


def test_incluye_todas_las_reglas_habilitadas_aunque_pasen_de_una_pagina(client, user_id):
    for _ in range(101):
        create_rule(user_id)

    data = client.get(URL).json()["data"]

    assert len(data["rules_state"]["rules"]) == 101


def test_entrega_preferencias_excluidas_publicadas_y_omite_despublicadas_sin_borrarlas(client, user_id):
    publicada = create_exercise("Cuello")
    despublicada = create_exercise("Hombros")
    for exercise_id, excluded in ((publicada, True), (despublicada, False)):
        response = client.put(
            f"/api/v1/me/exercise-preferences/{exercise_id}",
            json={
                "sets": 2, "active_seconds": None, "rest_seconds": 10,
                "allowed_context_ids": [], "excluded": excluded,
            },
            headers={"If-Match": '"0"'},
        )
        assert response.status_code == 200
    run("UPDATE ejercicio SET publicado = false WHERE ejercicio_id = :id", id=despublicada)

    data = client.get(URL).json()["data"]

    assert [(p["exercise_id"], p["excluded"]) for p in data["exercise_preferences"]] == [
        (str(publicada), True)
    ]
    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT count(*) FROM preferencia_ejercicio WHERE usuario_id = :id"), {"id": user_id}
        ).scalar_one() == 2


def test_dos_lecturas_concurrentes_aplican_cada_pendiente_una_sola_vez(user_id, monkeypatch):
    run("INSERT INTO limite_diario (usuario_id, minutos_base) VALUES (:user, 60)", user=user_id)
    run(
        """INSERT INTO limite_diario_pendiente (usuario_id, minutos_base, hora_reinicio,
               extensiones_habilitadas, max_extensiones_diarias, vigente_desde)
           VALUES (:user, 90, '04:00', true, 2, now() - interval '1 minute')""",
        user=user_id,
    )
    run(
        """INSERT INTO configuracion_pendiente (usuario_id, zona_horaria, vigente_desde)
           VALUES (:user, 'Europe/Madrid', now() - interval '1 minute')""",
        user=user_id,
    )
    barrera = Barrier(2)
    candado = Lock()
    lecturas = 0
    original = SqlConfigurationRepository.get_snapshot

    def get_snapshot_sincronizado(self, usuario):
        nonlocal lecturas
        resultado = original(self, usuario)
        with candado:
            lecturas += 1
            esperar = lecturas <= 2
        if esperar:
            barrera.wait(timeout=10)
        return resultado

    monkeypatch.setattr(SqlConfigurationRepository, "get_snapshot", get_snapshot_sincronizado)

    def leer(_):
        return client_for(user_id).get(URL)

    with ThreadPoolExecutor(max_workers=2) as pool:
        respuestas = list(pool.map(leer, range(2)))

    assert [respuesta.status_code for respuesta in respuestas] == [200, 200]
    for respuesta in respuestas:
        data = respuesta.json()["data"]
        assert data["settings"]["time_zone"] == "Europe/Madrid"
        assert data["settings"]["pending"] is None
        assert (data["daily_limit"]["base_minutes"], data["daily_limit"]["pending"]) == (90, None)
        assert data["config_version"] == 3
    with engine.connect() as connection:
        assert connection.execute(
            text("SELECT count(*) FROM limite_diario_pendiente WHERE usuario_id = :id"), {"id": user_id}
        ).scalar_one() == 0
        assert connection.execute(
            text("SELECT count(*) FROM configuracion_pendiente WHERE usuario_id = :id"), {"id": user_id}
        ).scalar_one() == 0
        assert connection.execute(
            text("SELECT version_configuracion FROM version_configuracion_usuario WHERE usuario_id = :id"),
            {"id": user_id},
        ).scalar_one() == 3
        assert connection.execute(
            text("SELECT version_registro FROM limite_diario WHERE usuario_id = :id"), {"id": user_id}
        ).scalar_one() == 2
