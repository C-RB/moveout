import hashlib
import uuid
from datetime import datetime, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import app
from app.modules.accounts.infrastructure.models import (
    AccountRow,
    ConfigurationRow,
    SessionRow,
    TermsAcceptanceRow,
    TermsVersionRow,
    UserConfigurationVersionRow,
)
from app.modules.accounts.infrastructure.repositories import SqlSessionRepository
from app.shared.config import settings
from app.shared.database import SessionLocal


@pytest.fixture
def client_publico() -> TestClient:
    return TestClient(app)


@pytest.fixture
def version_terminos_vigente(monkeypatch) -> str:
    version = f"prueba-{uuid.uuid4().hex[:8]}"
    monkeypatch.setattr(settings, "current_terms_version", version)
    with SessionLocal() as sesion:
        sesion.add(TermsVersionRow(version=version, text="Términos de prueba"))
        sesion.commit()
    return version


def _cuerpo_registro(version: str, **cambios) -> dict:
    cuerpo = {
        "email": "persona@example.cl",
        "password": "Una frase privada para MoveOut 2026",
        "password_confirmation": "Una frase privada para MoveOut 2026",
        "terms_accepted": True,
        "terms_version": version,
        "adult_confirmed": True,
        "name": "  Belén  ",
    }
    cuerpo.update(cambios)
    return cuerpo


def test_openapi_publica_rutas_y_respuestas_de_autenticacion(client_publico):
    esquema = client_publico.get("/openapi.json").json()
    registrar = esquema["paths"]["/api/v1/auth/register"]["post"]["responses"]
    iniciar = esquema["paths"]["/api/v1/auth/login"]["post"]["responses"]

    assert {"201", "409", "422", "429", "500"} <= set(registrar)
    assert "Cache-Control" in registrar["201"]["headers"]
    assert "Retry-After" in registrar["429"]["headers"]
    assert {"200", "401", "422", "429"} <= set(iniciar)
    assert "Cache-Control" in iniciar["200"]["headers"]
    assert "Retry-After" in iniciar["429"]["headers"]


def test_registro_crea_cuenta_configuracion_terminos_y_sesion_en_una_operacion(
    client_publico, version_terminos_vigente
):
    cuerpo = _cuerpo_registro(version_terminos_vigente)

    respuesta = client_publico.post("/api/v1/auth/register", json=cuerpo)

    assert respuesta.status_code == 201
    assert respuesta.headers["cache-control"] == "no-store"
    datos = respuesta.json()["data"]
    assert datos["user"]["email"] == "persona@example.cl"
    assert datos["user"]["name"] == "Belén"
    assert datos["tokens"]["token_type"] == "Bearer"
    assert datos["tokens"]["expires_in"] == 900
    assert len(datos["tokens"]["refresh_token"]) == 43

    claims = jwt.decode(
        datos["tokens"]["access_token"],
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
    )
    usuario_id = uuid.UUID(datos["user"]["id"])
    sesion_id = uuid.UUID(claims["sid"])
    assert claims["sub"] == str(usuario_id)

    with SessionLocal() as sesion:
        cuenta = sesion.get(AccountRow, usuario_id)
        configuracion = sesion.get(ConfigurationRow, usuario_id)
        revision = sesion.get(UserConfigurationVersionRow, usuario_id)
        aceptacion = sesion.get(TermsAcceptanceRow, (usuario_id, version_terminos_vigente))
        sesion_creada = sesion.get(SessionRow, sesion_id)
        assert cuenta is not None and cuenta.password_hash.startswith("$argon2id$")
        assert configuracion is not None and configuracion.time_zone == "America/Santiago"
        assert revision is not None and revision.version == 1
        assert aceptacion is not None
        assert sesion_creada is not None
        assert sesion_creada.refresh_token_hash == hashlib.sha256(
            datos["tokens"]["refresh_token"].encode("utf-8")
        ).hexdigest()
        assert sesion_creada.refresh_token_hash != datos["tokens"]["refresh_token"]


def test_registro_normaliza_correo_y_rechaza_correo_duplicado(
    client_publico, version_terminos_vigente
):
    cuerpo = _cuerpo_registro(version_terminos_vigente, email="  PERSONA@Example.CL ")

    primera = client_publico.post("/api/v1/auth/register", json=cuerpo)
    segunda = client_publico.post("/api/v1/auth/register", json=cuerpo)

    assert primera.status_code == 201
    assert primera.json()["data"]["user"]["email"] == "persona@example.cl"
    assert segunda.status_code == 409
    assert segunda.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"
    with SessionLocal() as sesion:
        assert sesion.scalar(select(func.count()).select_from(AccountRow)) == 1


def test_registro_rechaza_terminos_antiguos_y_sin_fila_publicada(
    client_publico, version_terminos_vigente, monkeypatch
):
    version_antigua = f"antigua-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as sesion:
        sesion.add(TermsVersionRow(version=version_antigua, text="Versión histórica"))
        sesion.commit()

    respuesta_antigua = client_publico.post(
        "/api/v1/auth/register",
        json=_cuerpo_registro(version_terminos_vigente, terms_version=version_antigua),
    )
    assert respuesta_antigua.status_code == 422
    assert respuesta_antigua.json()["error"]["code"] == "VALIDATION_ERROR"

    sin_fila = f"sin-{uuid.uuid4().hex[:8]}"
    monkeypatch.setattr(settings, "current_terms_version", sin_fila)
    respuesta_sin_fila = client_publico.post(
        "/api/v1/auth/register",
        json=_cuerpo_registro(sin_fila, email="otra@example.cl"),
    )
    assert respuesta_sin_fila.status_code == 500
    assert respuesta_sin_fila.json()["error"]["code"] == "TERMS_VERSION_UNAVAILABLE"
    with SessionLocal() as sesion:
        assert sesion.scalar(select(func.count()).select_from(AccountRow)) == 0


@pytest.mark.parametrize(
    "cambios",
    [
        {"terms_accepted": False},
        {"adult_confirmed": False},
        {"password_confirmation": "otra contraseña distinta"},
        {"password": "corta"},
        {"email": "no-es-correo"},
    ],
)
def test_registro_rechaza_cuerpo_invalido(client_publico, version_terminos_vigente, cambios):
    respuesta = client_publico.post(
        "/api/v1/auth/register",
        json=_cuerpo_registro(version_terminos_vigente, **cambios),
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"
    with SessionLocal() as sesion:
        assert sesion.scalar(select(func.count()).select_from(AccountRow)) == 0


def test_inicio_de_sesion_emite_nueva_sesion_y_respuesta_no_cacheable(
    client_publico, version_terminos_vigente
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    acceso = registro.json()["data"]["tokens"]["access_token"]

    inicio = client_publico.post(
        "/api/v1/auth/login",
        json={"email": " PERSONA@example.cl ", "password": "Una frase privada para MoveOut 2026"},
    )

    assert inicio.status_code == 200
    assert inicio.headers["cache-control"] == "no-store"
    tokens = inicio.json()["data"]["tokens"]
    claims = jwt.decode(tokens["access_token"], settings.jwt_secret, algorithms=["HS256"])
    assert claims["sid"] != jwt.decode(acceso, settings.jwt_secret, algorithms=["HS256"])["sid"]
    assert tokens["refresh_token"] != registro.json()["data"]["tokens"]["refresh_token"]


def test_credenciales_invalidas_no_revelan_si_existe_el_correo(
    client_publico, version_terminos_vigente
):
    client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    existente = client_publico.post(
        "/api/v1/auth/login",
        json={"email": "persona@example.cl", "password": "contraseña incorrecta"},
    )
    inexistente = client_publico.post(
        "/api/v1/auth/login",
        json={"email": "nadie@example.cl", "password": "contraseña incorrecta"},
    )

    assert existente.status_code == inexistente.status_code == 401
    assert existente.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert inexistente.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert existente.json()["error"]["message"] == inexistente.json()["error"]["message"]
    assert existente.json()["error"]["details"] == inexistente.json()["error"]["details"]


def test_jwt_se_invalida_al_revocar_la_sesion(
    client_publico, version_terminos_vigente
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    access_token = registro.json()["data"]["tokens"]["access_token"]
    claims = jwt.decode(access_token, settings.jwt_secret, algorithms=["HS256"])
    cliente_autenticado = TestClient(
        app, headers={"Authorization": f"Bearer {access_token}"}
    )

    assert cliente_autenticado.get("/api/v1/gamification/trophies").status_code == 200
    with SessionLocal() as sesion:
        SqlSessionRepository(sesion).revoke_session(
            uuid.UUID(claims["sid"]), datetime.now(timezone.utc)
        )
        sesion.commit()

    respuesta = cliente_autenticado.get("/api/v1/gamification/trophies")
    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["code"] == "UNAUTHENTICATED"


def test_registro_devuelve_429_con_retry_after_al_superar_el_limite(
    client_publico, version_terminos_vigente, monkeypatch
):
    monkeypatch.setattr(settings, "auth_register_limit", 1)
    cuerpo = _cuerpo_registro(version_terminos_vigente)
    primera = client_publico.post("/api/v1/auth/register", json=cuerpo)
    segunda = client_publico.post("/api/v1/auth/register", json=cuerpo)

    assert primera.status_code == 201
    assert segunda.status_code == 429
    assert int(segunda.headers["retry-after"]) >= 1
    assert segunda.json()["error"]["code"] == "RATE_LIMITED"


def test_inicio_de_sesion_devuelve_429_con_retry_after_al_superar_el_limite(
    client_publico, monkeypatch
):
    monkeypatch.setattr(settings, "auth_login_limit", 1)
    cuerpo = {"email": "nadie@example.cl", "password": "contraseña inválida"}
    primera = client_publico.post("/api/v1/auth/login", json=cuerpo)
    segunda = client_publico.post("/api/v1/auth/login", json=cuerpo)

    assert primera.status_code == 401
    assert segunda.status_code == 429
    assert int(segunda.headers["retry-after"]) >= 1
