from app.main import app
from app.modules.accounts.api.dependencies import get_profile_service
from fastapi.testclient import TestClient
from app.shared.config import settings
from conftest import run


def test_openapi_registra_las_diez_operaciones_de_belen_con_sus_modelos():
    esquema = app.openapi()
    operaciones = {
        (ruta, metodo)
        for ruta, item in esquema["paths"].items()
        for metodo in item
        if metodo in {"get", "post", "patch"}
        and (
            ruta.startswith("/api/v1/auth/")
            or ruta in {"/api/v1/me", "/api/v1/me/settings"}
        )
    }
    esperadas = {
        ("/api/v1/auth/register", "post"),
        ("/api/v1/auth/login", "post"),
        ("/api/v1/auth/refresh", "post"),
        ("/api/v1/auth/logout", "post"),
        ("/api/v1/auth/password/forgot", "post"),
        ("/api/v1/auth/password/reset", "post"),
        ("/api/v1/me", "get"),
        ("/api/v1/me", "patch"),
        ("/api/v1/me/settings", "get"),
        ("/api/v1/me/settings", "patch"),
    }

    assert operaciones == esperadas
    for ruta, metodo in esperadas:
        operacion = esquema["paths"][ruta][metodo]
        assert "responses" in operacion and operacion["responses"]
        if metodo == "patch":
            assert "requestBody" in operacion
        assert any(
            "content" in respuesta
            for codigo, respuesta in operacion["responses"].items()
            if codigo.startswith("2")
        ) or metodo == "post" and ruta.endswith("/logout") or metodo == "post" and ruta.endswith("/password/reset")


def test_error_interno_no_expone_mensaje_en_respuesta_ni_en_logs(client, caplog):
    secreto = "refresh-token-super-secreto-de-prueba"

    class ServicioPerfilConFalla:
        def get_profile(self, user_id):
            raise RuntimeError(secreto)

    app.dependency_overrides[get_profile_service] = lambda: ServicioPerfilConFalla()
    try:
        cliente = TestClient(app, headers=client.headers, raise_server_exceptions=False)
        respuesta = cliente.get("/api/v1/me")
    finally:
        app.dependency_overrides.pop(get_profile_service, None)

    assert respuesta.status_code == 500
    assert secreto not in respuesta.text
    assert secreto not in caplog.text


def test_sesion_real_funciona_en_los_modulos_y_logout_revoca_el_acceso(monkeypatch):
    monkeypatch.setattr(settings, "current_terms_version", "prueba-integracion")
    run("INSERT INTO version_terminos (version_terminos, texto) VALUES ('prueba-integracion', 'Texto de prueba')")
    publico = TestClient(app)
    clave = "Frase de prueba para integracion"
    registro = publico.post("/api/v1/auth/register", json={
        "email": "integracion@example.com", "password": clave, "password_confirmation": clave,
        "terms_accepted": True, "terms_version": "prueba-integracion", "adult_confirmed": True,
    })
    assert registro.status_code == 201, registro.text
    login = publico.post("/api/v1/auth/login", json={"email": "integracion@example.com", "password": clave})
    assert login.status_code == 200, login.text
    tokens = login.json()["data"]["tokens"]
    renovacion = publico.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert renovacion.status_code == 200, renovacion.text
    tokens = renovacion.json()["data"]
    autenticado = TestClient(app, headers={"Authorization": f"Bearer {tokens['access_token']}"})
    intervalo = "from=2026-10-05T00:00:00Z&to=2026-10-06T00:00:00Z"
    rutas = [
        "/me", "/me/settings", "/me/sync-state", "/me/daily-limit", "/me/rules-state",
        "/contexts", "/me/active-context", "/rules", "/exercises", "/gamification/trophies",
        "/me/consents", f"/interventions?{intervalo}", f"/pauses?{intervalo}",
        f"/usage-events?{intervalo}", f"/metrics?{intervalo}",
        "/metrics/weekly-summary?week_start=2026-10-05", f"/metrics/pilot-indicators?{intervalo}",
    ]
    for ruta in rutas:
        assert publico.get(f"/api/v1{ruta}").status_code == 401, ruta
        respuesta = autenticado.get(f"/api/v1{ruta}")
        assert respuesta.status_code == 200, (ruta, respuesta.text)

    cierre = publico.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]})
    assert cierre.status_code == 204
    for ruta in rutas:
        assert autenticado.get(f"/api/v1{ruta}").status_code == 401, ruta
    assert publico.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401
