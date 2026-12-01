import base64
import uuid

from conftest import client_for, create_user, run
from fastapi.testclient import TestClient

from app.main import app

URL = "/api/v1/gamification/trophies"


def create_trophy(name: str, *, secret: bool = False, target: int = 10) -> uuid.UUID:
    trophy_id = uuid.uuid4()
    run(
        """INSERT INTO definicion_trofeo (trofeo_id, nombre, rareza, secreto, condicion, meta)
           VALUES (:id, :name, :rarity, :secret, 'Condición', :target)""",
        id=trophy_id,
        name=name,
        rarity="SECRETO" if secret else "COMUN",
        secret=secret,
        target=target,
    )
    return trophy_id


def advance(user_id, trophy_id, current: int, unlocked: bool = False):
    run(
        """INSERT INTO trofeo_usuario (usuario_id, trofeo_id, avance_actual, fecha_desbloqueo)
           VALUES (:user, :trophy, :current, CASE WHEN :unlocked THEN now() END)""",
        user=user_id,
        trophy=trophy_id,
        current=current,
        unlocked=unlocked,
    )


def by_name(response) -> dict:
    return {item["name"]: item for item in response.json()["data"]}


def test_muestra_los_trofeos_con_el_avance_del_usuario(client, user_id):
    started = create_trophy("Constancia")
    create_trophy("Sin empezar")
    advance(user_id, started, current=4)

    trophies = by_name(client.get(URL))

    assert trophies["Constancia"]["progress"] == {"current": 4, "target": 10}
    assert trophies["Sin empezar"]["progress"] == {"current": 0, "target": 10}
    assert trophies["Constancia"]["unlocked"] is False
    assert trophies["Constancia"]["unlocked_at"] is None


def test_un_secreto_bloqueado_no_revela_nada(client):
    create_trophy("Nombre oculto", secret=True)

    response = client.get(URL)

    trophy = response.json()["data"][0]
    assert (trophy["name"], trophy["condition"], trophy["progress"]) == (None, None, None)
    assert trophy["rarity"] == "SECRETO" and trophy["secret"] is True
    assert "Nombre oculto" not in response.text


def test_un_secreto_desbloqueado_muestra_sus_datos(client, user_id):
    secret = create_trophy("Descubierto", secret=True, target=1)
    advance(user_id, secret, current=1, unlocked=True)

    trophy = by_name(client.get(URL))["Descubierto"]

    assert trophy["condition"] == "Condición"
    assert trophy["unlocked"] is True
    assert trophy["unlocked_at"].endswith("Z")


def test_filtra_por_desbloqueados(client, user_id):
    done = create_trophy("Logrado", target=1)
    create_trophy("Pendiente")
    advance(user_id, done, current=1, unlocked=True)

    assert list(by_name(client.get(URL, params={"unlocked": True}))) == ["Logrado"]
    assert list(by_name(client.get(URL, params={"unlocked": False}))) == ["Pendiente"]


def test_pagina_sin_filtrar_nombres_en_el_cursor(client):
    for name in ("Uno", "Dos", "Tres"):
        create_trophy(name)

    first = client.get(URL, params={"limit": 2})
    cursor = first.json()["pagination"]["next_cursor"]
    second = client.get(URL, params={"limit": 2, "cursor": cursor})

    decoded = base64.urlsafe_b64decode(cursor).decode()
    assert not any(name in decoded for name in ("Uno", "Dos", "Tres"))
    assert len(by_name(first) | by_name(second)) == 3
    assert second.json()["pagination"] == {"next_cursor": None, "has_more": False}


def test_cada_persona_ve_su_propio_avance(client, user_id):
    trophy = create_trophy("Constancia")
    advance(user_id, trophy, current=7)

    other = by_name(client_for(create_user()).get(URL))["Constancia"]

    assert other["progress"]["current"] == 0


def test_exige_sesion(client):
    assert TestClient(app).get(URL).status_code == 401
    assert client.get(URL, params={"cursor": "x"}).status_code == 400
