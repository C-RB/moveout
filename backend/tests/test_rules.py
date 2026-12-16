from conftest import create_rule, create_user
from fastapi.testclient import TestClient

from app.main import app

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
