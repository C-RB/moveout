import unicodedata

MIN_PASSWORD_CODEPOINTS = 15
MAX_PASSWORD_CODEPOINTS = 128


class PasswordPolicyError(ValueError):
    """La contraseña no cumple la política de alta/cambio."""


def normalize_password(password: str) -> str:
    return unicodedata.normalize("NFC", password)


def validate_new_password(password: str) -> str:
    normalized = normalize_password(password)
    length = len(normalized)
    if not MIN_PASSWORD_CODEPOINTS <= length <= MAX_PASSWORD_CODEPOINTS:
        raise PasswordPolicyError(
            f"La contraseña debe tener entre {MIN_PASSWORD_CODEPOINTS} y "
            f"{MAX_PASSWORD_CODEPOINTS} caracteres"
        )
    return normalized


def normalize_email(email: str) -> str:
    return email.strip().lower()


def normalize_name(name: str | None) -> str | None:
    if name is None:
        return None
    normalized = name.strip()
    if not 1 <= len(normalized) <= 100:
        raise ValueError("El nombre debe tener entre 1 y 100 caracteres")
    return normalized
