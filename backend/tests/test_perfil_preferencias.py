from datetime import datetime, time, timedelta, timezone

from sqlalchemy import text

from app.modules.accounts.domain.timezone_rules import calcular_proximo_reinicio
from app.shared.database import engine
from conftest import run


def crear_preferencias(user_id, *, zone="America/Santiago", reset=time(0, 0)):
    run(
        "INSERT INTO configuracion (usuario_id, zona_horaria) VALUES (:user, :zone)",
        user=user_id,
        zone=zone,
    )
    run(
        "INSERT INTO version_configuracion_usuario (usuario_id) VALUES (:user)",
        user=user_id,
    )
    run(
        "INSERT INTO limite_diario (usuario_id, minutos_base, hora_reinicio) VALUES (:user, 60, :reset)",
        user=user_id,
        reset=reset,
    )


def test_perfil_muestra_solo_resumen_de_gamificacion(client, user_id):
    crear_preferencias(user_id)

    response = client.get("/api/v1/me")

    assert response.status_code == 200
    assert response.headers["etag"] == '"1"'
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["data"]["gamification"] == {
        "streak_days": 0,
        "challenge_completed": False,
        "trophies_unlocked": 0,
    }
    assert "xp" not in response.json()["data"]["gamification"]


def test_actualizar_nombre_recorta_y_rechaza_version_obsoleta(client, user_id):
    crear_preferencias(user_id)

    response = client.patch("/api/v1/me", headers={"If-Match": '"1"'}, json={"name": "  Belén  "})
    assert response.status_code == 200
    assert response.json()["data"]["name"] == "Belén"
    assert response.headers["etag"] == '"2"'

    conflict = client.patch("/api/v1/me", headers={"If-Match": '"1"'}, json={"name": "Otro"})
    assert conflict.status_code == 412
    assert conflict.json()["error"]["code"] == "VERSION_CONFLICT"


def test_preferencias_programan_zona_y_aplican_revisiones_al_vencer(client, user_id):
    crear_preferencias(user_id)
    before = client.get("/api/v1/me/settings")
    assert before.status_code == 200
    response = client.patch(
        "/api/v1/me/settings",
        headers={"If-Match": before.headers["etag"]},
        json={"intervention_level": "INSISTENCIA", "time_zone": "Europe/Madrid"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["time_zone"] == "America/Santiago"
    assert response.json()["data"]["intervention_level"] == "INSISTENCIA"
    assert response.json()["data"]["pending"]["time_zone"] == "Europe/Madrid"
    with engine.connect() as connection:
        revision_despues_del_nivel = connection.execute(
            text("SELECT version_configuracion FROM version_configuracion_usuario WHERE usuario_id = :user"),
            {"user": user_id},
        ).scalar_one()
    assert revision_despues_del_nivel == 2

    # Programar el cambio no modifica la revisión global; el nivel sí es efectivo.
    run(
        "UPDATE configuracion_pendiente SET vigente_desde = :past WHERE usuario_id = :user",
        past=datetime.now(timezone.utc) - timedelta(seconds=1),
        user=user_id,
    )
    applied = client.get("/api/v1/me/settings")
    assert applied.status_code == 200
    assert applied.json()["data"]["time_zone"] == "Europe/Madrid"
    assert applied.json()["data"]["pending"] is None
    with engine.connect() as connection:
        revision_despues_de_zona = connection.execute(
            text("SELECT version_configuracion FROM version_configuracion_usuario WHERE usuario_id = :user"),
            {"user": user_id},
        ).scalar_one()
    assert revision_despues_de_zona == 3
    version = client.get("/api/v1/me").json()["data"]["version"]
    assert version == 1


def test_preferencias_rechazan_zona_invalida_y_if_match_sin_comillas(client, user_id):
    crear_preferencias(user_id)
    invalid_zone = client.patch(
        "/api/v1/me/settings", headers={"If-Match": '"1"'}, json={"time_zone": "Invalid/Zone"}
    )
    assert invalid_zone.status_code == 422
    invalid_etag = client.patch(
        "/api/v1/me/settings", headers={"If-Match": "1"}, json={"intervention_level": "SUAVE"}
    )
    assert invalid_etag.status_code == 422


def test_reinicio_dst_elige_instante_determinista():
    inexistente = calcular_proximo_reinicio(
        datetime(2026, 3, 8, 5, 0, tzinfo=timezone.utc), "America/New_York", time(2, 30)
    )
    repetida = calcular_proximo_reinicio(
        datetime(2026, 11, 1, 4, 0, tzinfo=timezone.utc), "America/New_York", time(1, 30)
    )

    assert inexistente == datetime(2026, 3, 8, 7, 30, tzinfo=timezone.utc)
    assert repetida == datetime(2026, 11, 1, 5, 30, tzinfo=timezone.utc)
