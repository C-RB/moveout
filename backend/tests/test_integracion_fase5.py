from app.main import app
from app.modules.accounts.api.dependencies import get_profile_service
from fastapi.testclient import TestClient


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
