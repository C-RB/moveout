import uuid

import pytest
from conftest import client_for, create_intervention, create_rule, create_user
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app
from app.shared.database import engine

URL = "/api/v1/rules"


def ids(response) -> list[str]:
    return [rule["id"] for rule in response.json()["data"]]


def test_lista_reglas_con_el_formato_del_contrato(client, user_id):
    long_session = create_rule(user_id, "LONG_SESSION", app_packages=("com.b.ejemplo", "com.a.ejemplo"))
    frequent_use = create_rule(user_id, "FREQUENT_USE")

    response = client.get(URL)

    assert response.status_code == 200
    body = response.json()
    assert body["pagination"] == {"next_cursor": None, "has_more": False}
    by_id = {rule["id"]: rule for rule in body["data"]}
    sesion = by_id[str(long_session)]
    assert sesion.keys() == {
        "id", "type", "app_packages", "enabled", "max_minutes", "rest_minutes", "version", "updated_at"
    }
    assert sesion["type"] == "LONG_SESSION"
    assert sesion["app_packages"] == ["com.a.ejemplo", "com.b.ejemplo"]
    assert (sesion["enabled"], sesion["max_minutes"], sesion["rest_minutes"], sesion["version"]) == (
        True, 30, 5, 1
    )
    assert sesion["updated_at"].endswith("Z")
    frecuente = by_id[str(frequent_use)]
    assert frecuente.keys() == {
        "id", "type", "app_packages", "enabled", "max_usage_minutes", "window_minutes", "version",
        "updated_at",
    }
    assert (frecuente["max_usage_minutes"], frecuente["window_minutes"]) == (20, 60)


def test_lista_solo_las_reglas_del_usuario_y_no_las_eliminadas(client, user_id):
    propia = create_rule(user_id)
    create_rule(user_id, deleted=True)
    create_rule(create_user())

    assert ids(client.get(URL)) == [str(propia)]


def test_filtra_por_enabled(client, user_id):
    activa = create_rule(user_id, enabled=True)
    pausada = create_rule(user_id, enabled=False)

    assert ids(client.get(URL, params={"enabled": "true"})) == [str(activa)]
    assert ids(client.get(URL, params={"enabled": "false"})) == [str(pausada)]
    assert set(ids(client.get(URL))) == {str(activa), str(pausada)}


def test_pagina_con_cursor_sin_repetir_ni_saltar_reglas(client, user_id):
    creadas = {str(create_rule(user_id, tipo)) for tipo in ["LONG_SESSION", "FREQUENT_USE"] * 3}

    vistas, cursor = [], None
    for _ in range(3):
        params = {"limit": 2} | ({"cursor": cursor} if cursor else {})
        body = client.get(URL, params=params).json()
        vistas += [rule["id"] for rule in body["data"]]
        cursor = body["pagination"]["next_cursor"]
        assert body["pagination"]["has_more"] == (cursor is not None)

    assert cursor is None
    assert len(vistas) == 6 and set(vistas) == creadas


def test_el_cursor_respeta_el_filtro(client, user_id):
    activas = {str(create_rule(user_id)) for _ in range(3)}
    create_rule(user_id, enabled=False)

    primera = client.get(URL, params={"enabled": "true", "limit": 2})
    cursor = primera.json()["pagination"]["next_cursor"]
    segunda = client.get(URL, params={"enabled": "true", "limit": 2, "cursor": cursor})

    assert set(ids(primera) + ids(segunda)) == activas
    assert segunda.json()["pagination"]["has_more"] is False


def test_cursor_invalido_responde_400(client):
    response = client.get(URL, params={"cursor": "no-es-un-cursor"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CURSOR"


def test_limite_fuera_de_rango_o_enabled_invalido_responde_422(client):
    for params in ({"limit": 0}, {"limit": 101}, {"enabled": "quizas"}):
        response = client.get(URL, params=params)

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_sin_token_responde_401():
    response = TestClient(app).get(URL)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_lista_vacia_sin_reglas(client):
    body = client.get(URL).json()

    assert body == {"data": [], "pagination": {"next_cursor": None, "has_more": False}}


def body(**changes) -> dict:
    values = {
        "operation_id": str(uuid.uuid4()),
        "type": "LONG_SESSION",
        "app_packages": ["com.app.ejemplo"],
        "enabled": True,
        "max_minutes": 30,
        "rest_minutes": 5,
    }
    return {key: value for key, value in {**values, **changes}.items() if value is not ...}


FREQUENT_USE = {
    "type": "FREQUENT_USE", "max_minutes": ..., "rest_minutes": ...,
    "max_usage_minutes": 20, "window_minutes": 60,
}


def scalar(statement: str, **values):
    with engine.connect() as connection:
        return connection.execute(text(statement), values).scalar_one()


def stored_rules() -> int:
    return scalar("SELECT count(*) FROM regla")


def config_version(user_id: uuid.UUID) -> int | None:
    return scalar(
        """SELECT max(version_configuracion) FROM version_configuracion_usuario
           WHERE usuario_id = :id""",
        id=user_id,
    )


def test_crea_una_regla_de_sesion_larga_con_el_formato_del_contrato(client):
    response = client.post(URL, json=body(app_packages=["com.b.ejemplo", "com.a.ejemplo"]))

    assert response.status_code == 201
    rule = response.json()["data"]
    assert rule.keys() == {
        "id", "type", "app_packages", "enabled", "max_minutes", "rest_minutes", "version", "updated_at"
    }
    assert rule["app_packages"] == ["com.a.ejemplo", "com.b.ejemplo"]
    assert (rule["type"], rule["max_minutes"], rule["rest_minutes"], rule["version"]) == (
        "LONG_SESSION", 30, 5, 1
    )
    assert rule["updated_at"].endswith("Z")
    assert ids(client.get(URL)) == [rule["id"]]


def test_crea_una_regla_de_uso_frecuente(client):
    response = client.post(URL, json=body(**FREQUENT_USE, enabled=False))

    assert response.status_code == 201
    rule = response.json()["data"]
    assert (rule["type"], rule["enabled"], rule["max_usage_minutes"], rule["window_minutes"]) == (
        "FREQUENT_USE", False, 20, 60
    )
    assert "max_minutes" not in rule and "rest_minutes" not in rule


def test_acepta_descanso_cero_en_sesion_larga(client):
    response = client.post(URL, json=body(rest_minutes=0))

    assert response.status_code == 201
    assert response.json()["data"]["rest_minutes"] == 0


def test_crear_una_regla_incrementa_la_version_de_configuracion(client, user_id):
    antes = config_version(user_id) or 1

    client.post(URL, json=body())

    assert config_version(user_id) == antes + 1


@pytest.mark.parametrize("changes, field, issue", [
    ({"app_packages": []}, "app_packages", "empty"),
    ({"app_packages": ["com.app.ejemplo", "com.app.ejemplo"]}, "app_packages", "duplicated"),
    ({"max_minutes": 0}, "max_minutes", "too_small"),
    ({"rest_minutes": -1}, "rest_minutes", "too_small"),
    ({"rest_minutes": ...}, "rest_minutes", "required"),
    ({"window_minutes": 60}, "window_minutes", "not_allowed_for_type"),
    ({**FREQUENT_USE, "max_usage_minutes": 0}, "max_usage_minutes", "too_small"),
    ({**FREQUENT_USE, "window_minutes": ...}, "window_minutes", "required"),
    ({**FREQUENT_USE, "rest_minutes": 5}, "rest_minutes", "not_allowed_for_type"),
])
def test_rechaza_parametros_invalidos_o_incompatibles_con_el_tipo(client, changes, field, issue):
    response = client.post(URL, json=body(**changes))

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert {"field": field, "issue": issue} in error["details"]
    assert stored_rules() == 0


@pytest.mark.parametrize("changes", [
    {"type": "MAX_OPENINGS"},
    {"enabled": "true"},
    {"enabled": ...},
    {"app_packages": ...},
    {"app_packages": ["com app ejemplo"]},
    {"max_minutes": 30.5},
    {"max_minutes": "30"},
    {"max_minutes": 40000},
    {"max_openings": 3},
    {"operation_id": "no-es-uuid"},
])
def test_rechaza_cuerpos_mal_formados(client, changes):
    response = client.post(URL, json=body(**changes))

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert stored_rules() == 0


def test_un_reintento_identico_devuelve_la_misma_regla_sin_duplicarla(client, user_id):
    request = body(app_packages=["com.b.ejemplo", "com.a.ejemplo"])
    first = client.post(URL, json=request)
    version = config_version(user_id)

    retry = client.post(URL, json={**request, "app_packages": ["com.a.ejemplo", "com.b.ejemplo"]})

    assert (first.status_code, retry.status_code) == (201, 200)
    assert retry.json() == first.json()
    assert stored_rules() == 1
    assert config_version(user_id) == version


def test_el_mismo_operation_id_con_otro_cuerpo_responde_409(client):
    request = body()
    client.post(URL, json=request)

    response = client.post(URL, json={**request, "max_minutes": 45})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert stored_rules() == 1


def test_un_operation_id_usado_en_otra_operacion_responde_409(client):
    operation_id = str(uuid.uuid4())
    contexto = client.post("/api/v1/contexts", json={
        "operation_id": operation_id, "name": "Casa", "icon": "home", "location": None,
        "auto_activation": False, "allowed_activity_types": ["ESTIRAMIENTO"],
    })
    assert contexto.status_code == 201

    response = client.post(URL, json=body(operation_id=operation_id))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_reintentar_la_creacion_de_una_regla_eliminada_responde_409(client):
    request = body()
    rule_id = client.post(URL, json=request).json()["data"]["id"]
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE regla SET fecha_eliminacion = now() WHERE regla_id = :id"), {"id": rule_id}
        )

    response = client.post(URL, json=request)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "INVALID_STATE"


def test_el_mismo_operation_id_de_otra_persona_crea_su_propia_regla(client):
    request = body()
    client.post(URL, json=request)

    response = client_for(create_user()).post(URL, json=request)

    assert response.status_code == 201
    assert stored_rules() == 2


def test_crear_sin_token_responde_401():
    response = TestClient(app).post(URL, json=body())

    assert response.status_code == 401
    assert stored_rules() == 0


def patch(client, rule_id, changes: dict, version: int | str | None = 1):
    headers = {} if version is None else {"If-Match": f'"{version}"'}
    return client.patch(f"{URL}/{rule_id}", json=changes, headers=headers)


def test_edita_parcialmente_sube_la_version_y_devuelve_el_etag(client, user_id):
    rule_id = create_rule(user_id)
    antes = config_version(user_id) or 1

    response = patch(client, rule_id, {"max_minutes": 45})

    assert response.status_code == 200
    rule = response.json()["data"]
    assert (rule["max_minutes"], rule["rest_minutes"], rule["version"]) == (45, 5, 2)
    assert response.headers["ETag"] == '"2"'
    assert config_version(user_id) == antes + 1


def test_pausa_y_reactiva_una_regla(client, user_id):
    rule_id = create_rule(user_id)

    pausada = patch(client, rule_id, {"enabled": False}).json()["data"]
    reactivada = patch(client, rule_id, {"enabled": True}, version=2).json()["data"]

    assert (pausada["enabled"], reactivada["enabled"], reactivada["version"]) == (False, True, 3)
    assert ids(client.get(URL, params={"enabled": "true"})) == [str(rule_id)]


def test_reemplaza_las_apps_de_la_regla(client, user_id):
    rule_id = create_rule(user_id)

    response = patch(client, rule_id, {"app_packages": ["com.z.ejemplo", "com.b.ejemplo"]})

    assert response.json()["data"]["app_packages"] == ["com.b.ejemplo", "com.z.ejemplo"]


def test_cambia_de_tipo_con_los_campos_del_nuevo_y_retirando_los_anteriores(client, user_id):
    rule_id = create_rule(user_id, "LONG_SESSION")

    response = patch(client, rule_id, {
        "type": "FREQUENT_USE", "max_minutes": None, "rest_minutes": None,
        "max_usage_minutes": 20, "window_minutes": 90,
    })

    assert response.status_code == 200
    rule = response.json()["data"]
    assert (rule["type"], rule["max_usage_minutes"], rule["window_minutes"]) == ("FREQUENT_USE", 20, 90)
    assert "max_minutes" not in rule


@pytest.mark.parametrize("changes, field, issue", [
    ({"type": "FREQUENT_USE", "max_usage_minutes": 20, "window_minutes": 90}, "max_minutes",
     "not_allowed_for_type"),
    ({"type": "FREQUENT_USE", "max_minutes": None, "rest_minutes": None, "window_minutes": 90},
     "max_usage_minutes", "required"),
    ({"rest_minutes": None}, "rest_minutes", "required"),
    ({"max_minutes": 0}, "max_minutes", "too_small"),
    ({"window_minutes": 60}, "window_minutes", "not_allowed_for_type"),
    ({"app_packages": []}, "app_packages", "empty"),
    ({"app_packages": ["com.app.ejemplo", "com.app.ejemplo"]}, "app_packages", "duplicated"),
])
def test_valida_el_estado_final_de_la_regla(client, user_id, changes, field, issue):
    rule_id = create_rule(user_id, "LONG_SESSION")

    response = patch(client, rule_id, changes)

    assert response.status_code == 422
    assert {"field": field, "issue": issue} in response.json()["error"]["details"]
    assert scalar("SELECT version_registro FROM regla WHERE regla_id = :id", id=rule_id) == 1


@pytest.mark.parametrize("changes", [
    {}, {"type": None}, {"enabled": None}, {"app_packages": None}, {"max_openings": 3},
    {"enabled": "false"}, {"max_minutes": 40000},
])
def test_rechaza_patch_vacio_o_mal_formado(client, user_id, changes):
    response = patch(client, create_rule(user_id), changes)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_sin_if_match_responde_422(client, user_id):
    response = patch(client, create_rule(user_id), {"max_minutes": 45}, version=None)

    assert response.status_code == 422
    assert {"field": "If-Match", "issue": "required"} in response.json()["error"]["details"]


def test_con_una_version_vieja_responde_412_sin_cambiar_nada(client, user_id):
    rule_id = create_rule(user_id)
    patch(client, rule_id, {"max_minutes": 45})

    response = patch(client, rule_id, {"max_minutes": 50}, version=1)

    assert response.status_code == 412
    assert response.json()["error"]["code"] == "VERSION_CONFLICT"
    assert scalar("SELECT minutos_maximos FROM regla WHERE regla_id = :id", id=rule_id) == 45


def test_un_patch_sin_cambios_efectivos_no_sube_la_version(client, user_id):
    rule_id = create_rule(user_id)
    antes = config_version(user_id)

    response = patch(client, rule_id, {"max_minutes": 30, "enabled": True})

    assert response.status_code == 200
    assert response.json()["data"]["version"] == 1
    assert config_version(user_id) == antes


@pytest.mark.parametrize("propia, eliminada", [(False, False), (True, True)])
def test_no_edita_reglas_ajenas_ni_eliminadas(client, user_id, propia, eliminada):
    rule_id = create_rule(user_id if propia else create_user(), deleted=eliminada)

    response = patch(client, rule_id, {"max_minutes": 45})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert scalar("SELECT minutos_maximos FROM regla WHERE regla_id = :id", id=rule_id) == 30


def test_editar_una_regla_inexistente_responde_404(client):
    response = patch(client, uuid.uuid4(), {"max_minutes": 45})

    assert response.status_code == 404


def delete(client, rule_id, version: int | None = 1):
    headers = {} if version is None else {"If-Match": f'"{version}"'}
    return client.delete(f"{URL}/{rule_id}", headers=headers)


def test_elimina_logicamente_y_deja_de_listarse(client, user_id):
    rule_id = create_rule(user_id)
    otra = create_rule(user_id)
    antes = config_version(user_id) or 1

    response = delete(client, rule_id)

    assert response.status_code == 204
    assert response.content == b""
    assert ids(client.get(URL)) == [str(otra)]
    assert scalar(
        "SELECT fecha_eliminacion IS NOT NULL FROM regla WHERE regla_id = :id", id=rule_id
    ) is True
    assert config_version(user_id) == antes + 1


def test_eliminar_conserva_las_intervenciones_historicas(client, user_id):
    rule_id = create_rule(user_id)
    intervention_id = create_intervention(user_id, rule_ids=(rule_id,))

    delete(client, rule_id)

    assert scalar(
        "SELECT count(*) FROM intervencion_regla WHERE intervencion_id = :id AND regla_id = :rule",
        id=intervention_id, rule=rule_id,
    ) == 1


def test_una_regla_eliminada_ya_no_se_puede_editar_ni_eliminar(client, user_id):
    rule_id = create_rule(user_id)
    delete(client, rule_id)

    assert patch(client, rule_id, {"max_minutes": 45}, version=2).status_code == 404
    assert delete(client, rule_id, version=2).status_code == 404


def test_eliminar_sin_if_match_responde_422(client, user_id):
    rule_id = create_rule(user_id)

    response = delete(client, rule_id, version=None)

    assert response.status_code == 422
    assert ids(client.get(URL)) == [str(rule_id)]


def test_eliminar_con_una_version_vieja_responde_412(client, user_id):
    rule_id = create_rule(user_id)
    patch(client, rule_id, {"max_minutes": 45})

    response = delete(client, rule_id, version=1)

    assert response.status_code == 412
    assert response.json()["error"]["code"] == "VERSION_CONFLICT"
    assert ids(client.get(URL)) == [str(rule_id)]


def test_no_elimina_reglas_de_otra_persona(client):
    ajena = create_rule(create_user())

    response = delete(client, ajena)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
    assert scalar("SELECT fecha_eliminacion IS NULL FROM regla WHERE regla_id = :id", id=ajena) is True


def test_eliminar_una_regla_inexistente_responde_404(client):
    assert delete(client, uuid.uuid4()).status_code == 404


def test_eliminar_sin_token_responde_401(user_id):
    rule_id = create_rule(user_id)

    assert TestClient(app).delete(f"{URL}/{rule_id}", headers={"If-Match": '"1"'}).status_code == 401
