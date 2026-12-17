import hashlib
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.main import app
from app.modules.accounts.api.dependencies import get_password_reset_email_sender
from app.modules.accounts.infrastructure.models import (
    AccountRow,
    ConfigurationRow,
    PasswordResetTokenRow,
    SessionRow,
    TermsAcceptanceRow,
    TermsVersionRow,
    UserConfigurationVersionRow,
)
from app.modules.accounts.infrastructure.repositories import SqlSessionRepository
from app.modules.accounts.domain.security import hash_opaque_token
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


class CorreoDePrueba:
    disponible = True

    def __init__(self):
        self.enviados: list[tuple[str, str]] = []
        self.intentos: list[tuple[str, str]] = []
        self.fallar = False

    def enviar_restablecimiento(self, correo: str, token: str) -> None:
        self.intentos.append((correo, token))
        if self.fallar:
            raise RuntimeError(f"No entregar a {correo}: {token}")
        self.enviados.append((correo, token))


@pytest.fixture
def correo_de_prueba():
    correo = CorreoDePrueba()
    app.dependency_overrides[get_password_reset_email_sender] = lambda: correo
    yield correo
    app.dependency_overrides.pop(get_password_reset_email_sender, None)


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


@pytest.mark.parametrize("valor", [None, 123, [], {}])
def test_campos_de_tipo_invalido_responden_422(client_publico, client, valor):
    casos = [
        (client_publico, "/api/v1/auth/login", {"email": "prueba@example.com", "password": valor}),
        (client_publico, "/api/v1/auth/register", _cuerpo_registro("prueba", name=valor)),
        (client_publico, "/api/v1/auth/password/reset", {
            "reset_token": "x" * 43, "password": valor, "password_confirmation": valor,
        }),
    ]
    for cliente, ruta, cuerpo in casos:
        if ruta.endswith("register") and valor is None:
            # El nombre es opcional en el registro.
            continue
        respuesta = cliente.post(ruta, json=cuerpo)
        assert respuesta.status_code == 422, ruta
        assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"
    respuesta = client.patch("/api/v1/me", headers={"If-Match": '"1"'}, json={"name": valor})
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "VALIDATION_ERROR"


def test_token_invalido_no_calcula_hash_de_contrasena(client_publico, monkeypatch):
    from app.modules.accounts.infrastructure.crypto import Argon2PasswordHasher

    def hash_no_permitido(self, password):
        raise AssertionError("No se debe calcular Argon2 para un token inexistente")

    monkeypatch.setattr(Argon2PasswordHasher, "hash", hash_no_permitido)
    respuesta = client_publico.post("/api/v1/auth/password/reset", json={
        "reset_token": "x" * 43, "password": "Frase de prueba segura",
        "password_confirmation": "Frase de prueba segura",
    })
    assert respuesta.status_code == 422
    assert respuesta.json()["error"]["code"] == "INVALID_RESET_TOKEN"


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

    paths = esquema["paths"]
    renovar = paths["/api/v1/auth/refresh"]["post"]["responses"]
    cerrar = paths["/api/v1/auth/logout"]["post"]["responses"]
    recuperar = paths["/api/v1/auth/password/forgot"]["post"]["responses"]
    restablecer = paths["/api/v1/auth/password/reset"]["post"]["responses"]
    assert {"200", "401", "422", "429"} <= set(renovar)
    assert "Retry-After" in renovar["429"]["headers"]
    assert {"204", "401", "422", "429"} <= set(cerrar)
    assert {"202", "422", "429", "503"} <= set(recuperar)
    assert {"204", "422", "429"} <= set(restablecer)


def test_renovacion_rota_refresh_y_reutilizar_el_anterior_revoca_la_familia(
    client_publico, version_terminos_vigente
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    assert registro.status_code == 201, registro.text
    credenciales_iniciales = registro.json()["data"]["tokens"]
    renovar = client_publico.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": credenciales_iniciales["refresh_token"]},
    )

    assert renovar.status_code == 200
    assert renovar.headers["cache-control"] == "no-store"
    credenciales_nuevas = renovar.json()["data"]
    assert credenciales_nuevas["refresh_token"] != credenciales_iniciales["refresh_token"]
    assert credenciales_nuevas["access_token"] != credenciales_iniciales["access_token"]
    cliente_nuevo = TestClient(
        app, headers={"Authorization": f"Bearer {credenciales_nuevas['access_token']}"}
    )
    assert cliente_nuevo.get("/api/v1/gamification/trophies").status_code == 200

    repeticion = client_publico.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": credenciales_iniciales["refresh_token"]},
    )

    assert repeticion.status_code == 401
    assert repeticion.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"
    assert cliente_nuevo.get("/api/v1/gamification/trophies").status_code == 401
    with SessionLocal() as sesion:
        filas = sesion.scalars(select(SessionRow)).all()
        assert len(filas) == 2
        assert all(fila.revoked_at is not None for fila in filas)


def test_renovacion_rechaza_token_desconocido(client_publico):
    respuesta = client_publico.post(
        "/api/v1/auth/refresh", json={"refresh_token": "x" * 43}
    )

    assert respuesta.status_code == 401
    assert respuesta.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"


def test_renovacion_concurrente_reutiliza_un_solo_refresh_y_revoca_la_familia(
    client_publico, version_terminos_vigente
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    refresh = registro.json()["data"]["tokens"]["refresh_token"]
    barrera = Barrier(2)

    def renovar_en_paralelo():
        barrera.wait(timeout=5)
        with TestClient(app) as cliente_concurrente:
            return cliente_concurrente.post("/api/v1/auth/refresh", json={"refresh_token": refresh})

    with ThreadPoolExecutor(max_workers=2) as ejecutor:
        futuras = [ejecutor.submit(renovar_en_paralelo) for _ in range(2)]
        respuestas = [futura.result(timeout=15) for futura in futuras]

    assert sorted(respuesta.status_code for respuesta in respuestas) == [200, 401]
    credenciales_emitidas = next(
        respuesta.json()["data"] for respuesta in respuestas if respuesta.status_code == 200
    )
    cliente_nuevo = TestClient(
        app,
        headers={"Authorization": f"Bearer {credenciales_emitidas['access_token']}"},
    )
    assert cliente_nuevo.get("/api/v1/gamification/trophies").status_code == 401
    with SessionLocal() as sesion:
        assert all(fila.revoked_at is not None for fila in sesion.scalars(select(SessionRow)))


def test_cierre_de_sesion_es_idempotente_y_revoca_el_access_token(
    client_publico, version_terminos_vigente
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    credenciales = registro.json()["data"]["tokens"]
    cierre = {"refresh_token": credenciales["refresh_token"]}

    primera = client_publico.post("/api/v1/auth/logout", json=cierre)
    segunda = client_publico.post("/api/v1/auth/logout", json=cierre)
    cliente = TestClient(
        app, headers={"Authorization": f"Bearer {credenciales['access_token']}"}
    )

    assert primera.status_code == segunda.status_code == 204
    assert primera.content == segunda.content == b""
    assert cliente.get("/api/v1/gamification/trophies").status_code == 401


def test_solicitud_de_recuperacion_es_generica_y_entrega_el_token_fuera_de_http(
    client_publico, version_terminos_vigente, correo_de_prueba
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    correo_existente = registro.json()["data"]["user"]["email"]

    existente = client_publico.post(
        "/api/v1/auth/password/forgot", json={"email": correo_existente}
    )
    inexistente = client_publico.post(
        "/api/v1/auth/password/forgot", json={"email": "nadie@example.cl"}
    )

    assert existente.status_code == inexistente.status_code == 202
    assert existente.headers["cache-control"] == "no-store"
    assert existente.json() == {"data": {"status": "REQUEST_ACCEPTED"}}
    assert inexistente.json() == existente.json()
    assert len(correo_de_prueba.enviados) == 1
    destino, token = correo_de_prueba.enviados[0]
    assert destino == correo_existente
    assert token not in existente.text
    with SessionLocal() as sesion:
        fila = sesion.scalar(select(PasswordResetTokenRow))
        assert fila is not None
        assert fila.token_hash == hash_opaque_token(token)
        assert fila.token_hash != token
        assert (fila.expires_at - fila.created_at).total_seconds() <= 15 * 60


def test_recuperacion_sin_smtp_falla_igual_para_cuentas_existentes_o_ausentes(
    client_publico, version_terminos_vigente, monkeypatch
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "smtp_from_email", "")

    existente = client_publico.post(
        "/api/v1/auth/password/forgot",
        json={"email": registro.json()["data"]["user"]["email"]},
    )
    inexistente = client_publico.post(
        "/api/v1/auth/password/forgot", json={"email": "nadie@example.cl"}
    )

    assert existente.status_code == inexistente.status_code == 503
    assert existente.json()["error"]["code"] == inexistente.json()["error"]["code"]
    assert existente.json()["error"]["message"] == inexistente.json()["error"]["message"]
    assert existente.json()["error"]["details"] == inexistente.json()["error"]["details"]
    assert existente.json()["error"]["code"] == "EMAIL_DELIVERY_UNAVAILABLE"


def test_fallo_de_entrega_no_filtra_correo_ni_token_en_respuesta_o_logs(
    client_publico, version_terminos_vigente, correo_de_prueba, caplog
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    correo_de_prueba.fallar = True

    respuesta = client_publico.post(
        "/api/v1/auth/password/forgot",
        json={"email": registro.json()["data"]["user"]["email"]},
    )

    assert respuesta.status_code == 202
    assert "persona@example.cl" not in respuesta.text
    assert "token" not in respuesta.text.lower()
    assert "persona@example.cl" not in caplog.text
    assert all(token not in caplog.text for _, token in correo_de_prueba.intentos)


def test_restablecimiento_cambia_contrasena_consume_token_y_revoca_sesiones(
    client_publico, version_terminos_vigente, correo_de_prueba
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    credenciales = registro.json()["data"]["tokens"]
    sesion_id = jwt.decode(
        credenciales["access_token"], settings.jwt_secret, algorithms=["HS256"]
    )["sid"]
    correo = registro.json()["data"]["user"]["email"]
    client_publico.post("/api/v1/auth/password/forgot", json={"email": correo})
    token = correo_de_prueba.enviados[0][1]
    contrasena_nueva = "Nueva frase privada MoveOut 2026!"

    respuesta = client_publico.post(
        "/api/v1/auth/password/reset",
        json={
            "reset_token": token,
            "password": contrasena_nueva,
            "password_confirmation": contrasena_nueva,
        },
    )
    reuso = client_publico.post(
        "/api/v1/auth/password/reset",
        json={
            "reset_token": token,
            "password": contrasena_nueva,
            "password_confirmation": contrasena_nueva,
        },
    )
    cliente = TestClient(
        app, headers={"Authorization": f"Bearer {credenciales['access_token']}"}
    )
    anterior = client_publico.post(
        "/api/v1/auth/login",
        json={"email": correo, "password": "Una frase privada para MoveOut 2026"},
    )
    nueva = client_publico.post(
        "/api/v1/auth/login", json={"email": correo, "password": contrasena_nueva}
    )

    assert respuesta.status_code == 204
    assert respuesta.content == b""
    assert reuso.status_code == 422
    assert reuso.json()["error"]["code"] == "INVALID_RESET_TOKEN"
    assert cliente.get("/api/v1/gamification/trophies").status_code == 401
    assert anterior.status_code == 401
    assert nueva.status_code == 200
    with SessionLocal() as sesion:
        fila = sesion.scalar(select(PasswordResetTokenRow))
        assert fila is not None and fila.used_at is not None
        sesion_revocada = sesion.get(SessionRow, uuid.UUID(sesion_id))
        assert sesion_revocada is not None and sesion_revocada.revoked_at is not None


def test_nuevo_token_de_recuperacion_invalida_los_anteriores(
    client_publico, version_terminos_vigente, correo_de_prueba
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    correo = registro.json()["data"]["user"]["email"]
    client_publico.post("/api/v1/auth/password/forgot", json={"email": correo})
    primer_token = correo_de_prueba.enviados[0][1]
    client_publico.post("/api/v1/auth/password/forgot", json={"email": correo})
    segundo_token = correo_de_prueba.enviados[1][1]
    cuerpo = {
        "password": "Nueva frase privada MoveOut 2026!",
        "password_confirmation": "Nueva frase privada MoveOut 2026!",
    }

    anterior = client_publico.post(
        "/api/v1/auth/password/reset", json={**cuerpo, "reset_token": primer_token}
    )
    vigente = client_publico.post(
        "/api/v1/auth/password/reset", json={**cuerpo, "reset_token": segundo_token}
    )

    assert anterior.status_code == 422
    assert anterior.json()["error"]["code"] == "INVALID_RESET_TOKEN"
    assert vigente.status_code == 204


def test_tokens_vencidos_y_credenciales_de_restauracion_invalidas_se_rechazan(
    client_publico, version_terminos_vigente, correo_de_prueba
):
    registro = client_publico.post(
        "/api/v1/auth/register", json=_cuerpo_registro(version_terminos_vigente)
    )
    correo = registro.json()["data"]["user"]["email"]
    client_publico.post("/api/v1/auth/password/forgot", json={"email": correo})
    token = correo_de_prueba.enviados[0][1]
    with SessionLocal() as sesion:
        fila = sesion.scalar(select(PasswordResetTokenRow))
        assert fila is not None
        fila.expires_at = datetime.now(timezone.utc)
        sesion.commit()

    vencido = client_publico.post(
        "/api/v1/auth/password/reset",
        json={
            "reset_token": token,
            "password": "Nueva frase privada MoveOut 2026!",
            "password_confirmation": "Nueva frase privada MoveOut 2026!",
        },
    )
    desajuste = client_publico.post(
        "/api/v1/auth/password/reset",
        json={
            "reset_token": "x" * 43,
            "password": "Nueva frase privada MoveOut 2026!",
            "password_confirmation": "Otra frase privada MoveOut 2026!",
        },
    )

    assert vencido.status_code == 422
    assert vencido.json()["error"]["code"] == "INVALID_RESET_TOKEN"
    assert desajuste.status_code == 422
    assert desajuste.json()["error"]["code"] == "VALIDATION_ERROR"


def test_solicitud_de_recuperacion_devuelve_429_con_retry_after(
    client_publico, correo_de_prueba, monkeypatch
):
    monkeypatch.setattr(settings, "auth_password_forgot_limit", 1)
    cuerpo = {"email": "nadie@example.cl"}
    primera = client_publico.post("/api/v1/auth/password/forgot", json=cuerpo)
    segunda = client_publico.post("/api/v1/auth/password/forgot", json=cuerpo)

    assert primera.status_code == 202
    assert segunda.status_code == 429
    assert int(segunda.headers["retry-after"]) >= 1


def test_restablecimiento_devuelve_429_con_retry_after(client_publico, monkeypatch):
    monkeypatch.setattr(settings, "auth_password_reset_limit", 1)
    cuerpo = {
        "reset_token": "x" * 43,
        "password": "Nueva frase privada MoveOut 2026!",
        "password_confirmation": "Nueva frase privada MoveOut 2026!",
    }
    primera = client_publico.post("/api/v1/auth/password/reset", json=cuerpo)
    segunda = client_publico.post("/api/v1/auth/password/reset", json=cuerpo)

    assert primera.status_code == 422
    assert segunda.status_code == 429
    assert int(segunda.headers["retry-after"]) >= 1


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
