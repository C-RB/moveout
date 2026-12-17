import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from pydantic import ValidationError

from app.modules.accounts.domain.policies import (  # noqa: E402
    PasswordPolicyError,
    normalizar_correo,
    normalizar_nombre,
    normalizar_contrasena,
    validar_nueva_contrasena,
)
from app.modules.accounts.infrastructure.crypto import (  # noqa: E402
    Argon2PasswordHasher,
    OpaqueTokenGenerator,
    PasswordHashError,
    hash_opaque_token,
)
from app.modules.accounts.infrastructure.models import (  # noqa: E402
    AccountRow,
    ConfigurationRow,
    PendingConfigurationRow,
    PasswordResetTokenRow,
    SessionRow,
    TermsAcceptanceRow,
    TermsVersionRow,
    UserConfigurationVersionRow,
)
from app.modules.accounts.domain.entities import (  # noqa: E402
    Account,
    PasswordResetToken,
    UserSession,
)
from app.modules.accounts.infrastructure.repositories import (  # noqa: E402
    SqlAccountRepository,
    SqlConfigurationRepository,
    SqlPasswordResetRepository,
    SqlSessionRepository,
    SqlTermsRepository,
)
from app.shared.database import SessionLocal  # noqa: E402
from sqlalchemy import select  # noqa: E402
from app.modules.accounts.infrastructure.tokens import JwtAccessTokenIssuer  # noqa: E402
from app.shared.config import Settings  # noqa: E402


@pytest.mark.parametrize("ssl, starttls", [(True, False), (False, True)])
def test_autenticacion_smtp_acepta_conexion_cifrada(ssl, starttls):
    configuracion = Settings(
        database_url="postgresql+psycopg://test:test@localhost/moveout_test",
        jwt_secret="secreto-de-prueba-de-al-menos-32-bytes",
        smtp_username="cuenta@example.com", smtp_password="clave-de-prueba",
        smtp_use_ssl=ssl, smtp_starttls=starttls,
    )
    assert configuracion.smtp_use_ssl == ssl
    assert configuracion.smtp_starttls == starttls


def test_autenticacion_smtp_rechaza_conexion_sin_cifrar():
    with pytest.raises(ValidationError, match="requiere SSL o STARTTLS"):
        Settings(
            database_url="postgresql+psycopg://test:test@localhost/moveout_test",
            jwt_secret="secreto-de-prueba-de-al-menos-32-bytes",
            smtp_username="cuenta@example.com", smtp_password="clave-de-prueba",
            smtp_use_ssl=False, smtp_starttls=False,
        )


def test_politica_de_contrasena_cuenta_puntos_unicode_y_acepta_limites():
    assert len(validar_nueva_contrasena("á" * 15)) == 15
    assert len(validar_nueva_contrasena("a" * 128)) == 128


@pytest.mark.parametrize("contrasena", ["a" * 14, "a" * 129])
def test_politica_de_contrasena_rechaza_longitudes_fuera_de_limite(contrasena: str):
    with pytest.raises(PasswordPolicyError):
        validar_nueva_contrasena(contrasena)


def test_contrasena_se_normaliza_a_nfc_antes_de_validar_longitud():
    descompuesta = "a" * 14 + "e\u0301"

    assert normalizar_contrasena(descompuesta) == "a" * 14 + "é"
    assert validar_nueva_contrasena(descompuesta) == "a" * 14 + "é"


def test_correo_y_nombre_opcional_se_normalizan():
    assert normalizar_correo("  BELEN@Example.COM  ") == "belen@example.com"
    assert normalizar_nombre(None) is None
    assert normalizar_nombre("  Belén  ") == "Belén"


@pytest.mark.parametrize("nombre", ["", "   ", "x" * 101])
def test_nombre_rechaza_valores_vacios_o_muy_extensos(nombre: str):
    with pytest.raises(ValueError):
        normalizar_nombre(nombre)


def _crear_hash_contrasena() -> Argon2PasswordHasher:
    return Argon2PasswordHasher(
        Settings(
            database_url="postgresql+psycopg://test:test@localhost/moveout_test",
            jwt_secret="unit-test-secret-with-at-least-32-bytes",
            argon2_memory_cost_kib=19_456,
            argon2_time_cost=2,
            argon2_parallelism=1,
        )
    )


def test_hash_argon2id_verifica_contrasena_nfc_y_usa_sales_unicas():
    hasher = _crear_hash_contrasena()
    contrasena = "á" * 14 + "e\u0301"

    primer_hash = hasher.hash(contrasena)
    segundo_hash = hasher.hash(contrasena)

    assert primer_hash.startswith("$argon2id$")
    assert primer_hash != segundo_hash
    assert hasher.verify(primer_hash, "á" * 14 + "é")
    assert not hasher.verify(primer_hash, "z" * 15)
    assert not hasher.needs_rehash(primer_hash)


def test_hash_argon2id_rechaza_hash_persistido_invalido():
    hasher = _crear_hash_contrasena()

    with pytest.raises(PasswordHashError):
        hasher.verify("not-an-argon2-hash", "a" * 15)
    with pytest.raises(PasswordHashError):
        hasher.needs_rehash("not-an-argon2-hash")


def test_verificacion_de_contrasena_rechaza_valores_muy_extensos():
    hash_codificado = _crear_hash_contrasena().hash("a" * 15)

    assert not _crear_hash_contrasena().verify(hash_codificado, "a" * 129)


def test_tokens_opacos_tienen_256_bits_y_persisten_solo_el_resumen():
    generador = OpaqueTokenGenerator()
    token = generador.generate()

    assert len(token.value) == 43
    assert token.digest == hash_opaque_token(token.value)
    assert len(token.digest) == 64
    assert token.digest != token.value
    assert generador.generate().value != token.value


def test_jwt_incluye_atributos_esperados_y_respeta_vigencia():
    configuracion = Settings(
        database_url="postgresql+psycopg://test:test@localhost/moveout_test",
        jwt_secret="unit-test-secret-with-at-least-32-bytes",
        access_token_ttl_seconds=900,
    )
    usuario_id = uuid.uuid4()
    sesion_id = uuid.uuid4()
    emitido_en = datetime.now(timezone.utc).replace(microsecond=0)

    emitido = JwtAccessTokenIssuer(configuracion).issue(usuario_id, sesion_id, emitido_en)
    atributos = jwt.decode(emitido.value, configuracion.jwt_secret, algorithms=["HS256"])

    assert emitido.expires_in == 900
    assert atributos["sub"] == str(usuario_id)
    assert atributos["sid"] == str(sesion_id)
    assert atributos["iat"] == int(emitido_en.timestamp())
    assert atributos["exp"] - atributos["iat"] == 900
    assert uuid.UUID(atributos["jti"])


def test_jwt_rechaza_fecha_de_emision_sin_zona_horaria():
    with pytest.raises(ValueError, match="zona horaria"):
        JwtAccessTokenIssuer().issue(uuid.uuid4(), uuid.uuid4(), datetime(2026, 12, 10))


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("access_token_ttl_seconds", 901),
        ("refresh_token_ttl_days", 31),
        ("password_reset_token_ttl_minutes", 16),
        ("argon2_memory_cost_kib", 19_455),
        ("argon2_time_cost", 1),
        ("argon2_parallelism", 5),
        ("default_time_zone", "Not/A_Zone"),
        ("jwt_algorithm", "HS512"),
        ("auth_register_limit", 0),
        ("current_terms_version", "x" * 21),
    ],
)
def test_configuracion_rechaza_valores_fuera_de_politica(campo: str, valor):
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+psycopg://test:test@localhost/moveout_test",
            jwt_secret="unit-test-secret-with-at-least-32-bytes",
            **{campo: valor},
        )


@pytest.mark.parametrize("secreto", ["short", "á" * 15])
def test_configuracion_exige_32_bytes_para_secreto_jwt(secreto: str):
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+psycopg://test:test@localhost/moveout_test",
            jwt_secret=secreto,
        )


def test_modelos_de_cuenta_mapean_tablas_y_columnas_existentes():
    assert AccountRow.__tablename__ == "usuario"
    assert {
        "usuario_id",
        "email",
        "password_hash",
        "nombre_completo",
        "version_registro",
    } <= set(AccountRow.__table__.c.keys())
    assert SessionRow.__tablename__ == "sesion"
    assert {
        "sesion_id",
        "usuario_id",
        "familia_sesion_id",
        "token_renovacion_hash",
        "fecha_creacion",
        "fecha_expiracion",
        "fecha_revocacion",
    } == set(SessionRow.__table__.c.keys())
    assert PasswordResetTokenRow.__tablename__ == "token_restablecimiento_password"
    assert TermsVersionRow.__tablename__ == "version_terminos"
    assert TermsAcceptanceRow.__tablename__ == "aceptacion_terminos"
    assert ConfigurationRow.__tablename__ == "configuracion"
    assert UserConfigurationVersionRow.__tablename__ == "version_configuracion_usuario"


def test_claves_foraneas_de_cuenta_preservan_relaciones_de_base():
    assert any(
        foreign_key.target_fullname == "usuario.usuario_id"
        for foreign_key in SessionRow.__table__.c.usuario_id.foreign_keys
    )
    assert any(
        foreign_key.target_fullname == "version_terminos.version_terminos"
        for foreign_key in TermsAcceptanceRow.__table__.c.version_terminos.foreign_keys
    )
    assert any(
        foreign_key.target_fullname == "usuario.usuario_id"
        for foreign_key in ConfigurationRow.__table__.c.usuario_id.foreign_keys
    )
    assert any(
        foreign_key.target_fullname == "configuracion.usuario_id"
        for foreign_key in PendingConfigurationRow.__table__.c.usuario_id.foreign_keys
    )


def test_repositorio_de_cuenta_consulta_por_id_y_actualiza_contrasena(user_id):
    with SessionLocal() as sesion:
        repositorio = SqlAccountRepository(sesion)
        cuenta = repositorio.get(user_id)

        assert cuenta is not None
        assert cuenta.id == user_id
        assert repositorio.get_by_email(cuenta.email) == cuenta
        assert repositorio.update_password(user_id, "hash-actualizado")
        assert not repositorio.update_password(uuid.uuid4(), "hash-inexistente")
        sesion.commit()

    with SessionLocal() as sesion:
        cuenta_actualizada = sesion.get(AccountRow, user_id)
        assert cuenta_actualizada is not None
        assert cuenta_actualizada.password_hash == "hash-actualizado"


def test_repositorio_de_sesiones_rota_y_revoca_la_familia(user_id):
    ahora = datetime.now(timezone.utc)
    familia_id = uuid.uuid4()
    sesion_id = uuid.uuid4()
    nueva_sesion_id = uuid.uuid4()
    sesion_inicial = UserSession(
        id=sesion_id,
        user_id=user_id,
        family_id=familia_id,
        refresh_token_hash="resumen-inicial",
        created_at=ahora,
        expires_at=ahora + timedelta(days=30),
        revoked_at=None,
    )
    sesion_sucesora = UserSession(
        id=nueva_sesion_id,
        user_id=user_id,
        family_id=familia_id,
        refresh_token_hash="resumen-sucesor",
        created_at=ahora,
        expires_at=ahora + timedelta(days=30),
        revoked_at=None,
    )

    with SessionLocal() as sesion:
        repositorio = SqlSessionRepository(sesion)
        repositorio.add(sesion_inicial)
        sesion.commit()
        sesion_leida = repositorio.get_by_refresh_hash("resumen-inicial", for_update=True)
        assert sesion_leida is not None
        assert sesion_leida.id == sesion_inicial.id
        assert sesion_leida.user_id == user_id
        assert sesion_leida.refresh_token_hash == sesion_inicial.refresh_token_hash
        assert repositorio.rotate_refresh(
            sesion_id, "resumen-inicial", sesion_sucesora, ahora
        )
        sesion.commit()
        assert not repositorio.rotate_refresh(
            sesion_id, "resumen-inicial", sesion_sucesora, ahora
        )
        assert not repositorio.is_active(sesion_id, user_id, ahora)
        assert repositorio.is_active(nueva_sesion_id, user_id, ahora)
        assert repositorio.revoke_family(familia_id, ahora) == 1
        assert not repositorio.is_active(nueva_sesion_id, user_id, ahora)


def test_repositorio_de_recuperacion_impide_reutilizar_tokens(user_id):
    ahora = datetime.now(timezone.utc)
    token_id = uuid.uuid4()
    token = PasswordResetToken(
        id=token_id,
        user_id=user_id,
        token_hash="resumen-recuperacion",
        created_at=ahora,
        expires_at=ahora + timedelta(minutes=15),
        used_at=None,
    )
    token_vencido_id = uuid.uuid4()
    token_vencido = PasswordResetToken(
        id=token_vencido_id,
        user_id=user_id,
        token_hash="resumen-vencido",
        created_at=ahora - timedelta(minutes=20),
        expires_at=ahora - timedelta(minutes=5),
        used_at=None,
    )

    with SessionLocal() as sesion:
        repositorio = SqlPasswordResetRepository(sesion)
        repositorio.add(token)
        repositorio.add(token_vencido)
        sesion.commit()
        assert repositorio.get_by_hash(token.token_hash, for_update=True) == token
        assert repositorio.mark_used(token_id, ahora)
        assert not repositorio.mark_used(token_id, ahora)
        assert not repositorio.mark_used(token_vencido_id, ahora)
        sesion.commit()


def test_repositorios_registran_terminos_y_configuracion_inicial(user_id):
    version_terminos = f"prueba-{uuid.uuid4().hex[:8]}"
    with SessionLocal() as sesion:
        repositorio_configuracion = SqlConfigurationRepository(sesion)
        configuracion = repositorio_configuracion.create_initial(user_id, "America/Santiago")
        assert configuracion.user_id == user_id
        assert configuracion.version == 1

        repositorio_terminos = SqlTermsRepository(sesion)
        sesion.add(TermsVersionRow(version=version_terminos, text="Términos de prueba"))
        sesion.flush()
        version = repositorio_terminos.get_version(version_terminos)
        assert version is not None
        assert version.text == "Términos de prueba"
        repositorio_terminos.record_acceptance(
            user_id, version_terminos, datetime.now(timezone.utc)
        )
        sesion.commit()

    with SessionLocal() as sesion:
        assert sesion.get(ConfigurationRow, user_id) is not None
        assert sesion.get(UserConfigurationVersionRow, user_id).version == 1
        assert sesion.get(TermsAcceptanceRow, (user_id, version_terminos)) is not None


def test_repositorios_respetan_el_commit_y_rollback_de_la_transaccion(user_id):
    nuevo_usuario_id = uuid.uuid4()
    ahora = datetime.now(timezone.utc)
    cuenta = Account(
        id=nuevo_usuario_id,
        email="transaccion@example.cl",
        password_hash="hash-de-prueba",
        name=None,
        created_at=ahora,
        updated_at=ahora,
        version=1,
    )

    with SessionLocal() as sesion:
        SqlAccountRepository(sesion).add(cuenta)
        SqlConfigurationRepository(sesion).create_initial(nuevo_usuario_id, "America/Santiago")
        SqlSessionRepository(sesion).add(
            UserSession(
                id=uuid.uuid4(),
                user_id=nuevo_usuario_id,
                family_id=uuid.uuid4(),
                refresh_token_hash="resumen-transaccion",
                created_at=ahora,
                expires_at=ahora + timedelta(days=1),
                revoked_at=None,
            )
        )
        sesion.rollback()

    with SessionLocal() as sesion:
        assert sesion.get(AccountRow, nuevo_usuario_id) is None
        assert sesion.get(ConfigurationRow, nuevo_usuario_id) is None
        assert sesion.scalar(
            select(SessionRow.session_id).where(
                SessionRow.refresh_token_hash == "resumen-transaccion"
            )
        ) is None
