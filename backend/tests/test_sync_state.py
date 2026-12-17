import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from conftest import app, create_context, create_exercise, create_rule, create_user, run
from app.modules.contexts.application.context_service import ContextService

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
    assert pendiente["config_version"] == 1

    run("UPDATE configuracion_pendiente SET vigente_desde = now() - interval '1 minute' WHERE usuario_id = :user", user=user_id)
    aplicado = client.get(URL).json()["data"]
    assert aplicado["settings"]["time_zone"] == "Europe/Madrid"
    assert aplicado["settings"]["pending"] is None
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
    assert TestClient(app).get(URL).status_code == 401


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
