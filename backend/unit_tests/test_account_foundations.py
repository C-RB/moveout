import os
import uuid
from datetime import datetime, timezone

import jwt
import pytest
from pydantic import ValidationError

# Los módulos de infraestructura leen settings al importarse; estas pruebas no conectan a DB.
os.environ["DATABASE_URL"] = "postgresql+psycopg://test:test@localhost/moveout_test"
os.environ["JWT_SECRET"] = "unit-test-secret-with-at-least-32-bytes"

from app.modules.accounts.domain.policies import (  # noqa: E402
    PasswordPolicyError,
    normalize_email,
    normalize_name,
    normalize_password,
    validate_new_password,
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
from app.modules.accounts.infrastructure.tokens import JwtAccessTokenIssuer  # noqa: E402
from app.shared.config import Settings  # noqa: E402


def test_password_policy_counts_unicode_codepoints_and_accepts_boundaries():
    assert len(validate_new_password("á" * 15)) == 15
    assert len(validate_new_password("a" * 128)) == 128


@pytest.mark.parametrize("password", ["a" * 14, "a" * 129])
def test_password_policy_rejects_lengths_outside_limits(password: str):
    with pytest.raises(PasswordPolicyError):
        validate_new_password(password)


def test_password_is_normalized_to_nfc_before_length_validation():
    decomposed = "a" * 14 + "e\u0301"

    assert normalize_password(decomposed) == "a" * 14 + "é"
    assert validate_new_password(decomposed) == "a" * 14 + "é"


def test_email_and_optional_name_are_normalized():
    assert normalize_email("  BELEN@Example.COM  ") == "belen@example.com"
    assert normalize_name(None) is None
    assert normalize_name("  Belén  ") == "Belén"


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_name_rejects_empty_or_too_long_values(name: str):
    with pytest.raises(ValueError):
        normalize_name(name)


def _hasher() -> Argon2PasswordHasher:
    return Argon2PasswordHasher(
        Settings(
            database_url="postgresql+psycopg://test:test@localhost/moveout_test",
            jwt_secret="unit-test-secret-with-at-least-32-bytes",
            argon2_memory_cost_kib=19_456,
            argon2_time_cost=2,
            argon2_parallelism=1,
        )
    )


def test_argon2id_hash_verifies_nfc_password_and_uses_unique_salts():
    hasher = _hasher()
    password = "á" * 14 + "e\u0301"

    first_hash = hasher.hash(password)
    second_hash = hasher.hash(password)

    assert first_hash.startswith("$argon2id$")
    assert first_hash != second_hash
    assert hasher.verify(first_hash, "á" * 14 + "é")
    assert not hasher.verify(first_hash, "z" * 15)
    assert not hasher.needs_rehash(first_hash)


def test_argon2id_hash_rejects_invalid_persisted_hash():
    hasher = _hasher()

    with pytest.raises(PasswordHashError):
        hasher.verify("not-an-argon2-hash", "a" * 15)
    with pytest.raises(PasswordHashError):
        hasher.needs_rehash("not-an-argon2-hash")


def test_password_verification_rejects_overlong_values():
    encoded_hash = _hasher().hash("a" * 15)

    assert not _hasher().verify(encoded_hash, "a" * 129)


def test_opaque_tokens_have_256_bits_and_only_the_digest_is_stable():
    generator = OpaqueTokenGenerator()
    token = generator.generate()

    assert len(token.value) == 43
    assert token.digest == hash_opaque_token(token.value)
    assert len(token.digest) == 64
    assert token.digest != token.value
    assert generator.generate().value != token.value


def test_jwt_contains_expected_claims_and_respects_access_ttl():
    config = Settings(
        database_url="postgresql+psycopg://test:test@localhost/moveout_test",
        jwt_secret="unit-test-secret-with-at-least-32-bytes",
        access_token_ttl_seconds=900,
    )
    user_id = uuid.uuid4()
    session_id = uuid.uuid4()
    issued_at = datetime.now(timezone.utc).replace(microsecond=0)

    issued = JwtAccessTokenIssuer(config).issue(user_id, session_id, issued_at)
    claims = jwt.decode(issued.value, config.jwt_secret, algorithms=["HS256"])

    assert issued.expires_in == 900
    assert claims["sub"] == str(user_id)
    assert claims["sid"] == str(session_id)
    assert claims["iat"] == int(issued_at.timestamp())
    assert claims["exp"] - claims["iat"] == 900
    assert uuid.UUID(claims["jti"])


def test_jwt_rejects_naive_issue_datetime():
    with pytest.raises(ValueError, match="zona horaria"):
        JwtAccessTokenIssuer().issue(uuid.uuid4(), uuid.uuid4(), datetime(2026, 12, 10))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("access_token_ttl_seconds", 901),
        ("refresh_token_ttl_days", 31),
        ("password_reset_token_ttl_minutes", 16),
        ("argon2_memory_cost_kib", 19_455),
        ("argon2_time_cost", 1),
        ("argon2_parallelism", 5),
        ("default_time_zone", "Not/A_Zone"),
        ("jwt_algorithm", "HS512"),
    ],
)
def test_settings_rechaza_valores_fuera_de_politica(field: str, value):
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+psycopg://test:test@localhost/moveout_test",
            jwt_secret="unit-test-secret-with-at-least-32-bytes",
            **{field: value},
        )


@pytest.mark.parametrize("secret", ["short", "á" * 15])
def test_settings_exige_32_bytes_para_el_secreto_jwt(secret: str):
    with pytest.raises(ValidationError):
        Settings(
            database_url="postgresql+psycopg://test:test@localhost/moveout_test",
            jwt_secret=secret,
        )


def test_account_models_map_to_existing_database_tables_and_columns():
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


def test_account_model_foreign_keys_preserve_database_relations():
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
