import unicodedata

MIN_PUNTOS_CODIGO_CONTRASENA = 15
MAX_PUNTOS_CODIGO_CONTRASENA = 128


class PasswordPolicyError(ValueError):
    """La contraseña no cumple la política de alta/cambio."""


class CorreoYaRegistradoError(Exception):
    """La restricción única impide registrar un correo existente."""


def normalizar_contrasena(contrasena: str) -> str:
    return unicodedata.normalize("NFC", contrasena)


def validar_nueva_contrasena(contrasena: str) -> str:
    normalizada = normalizar_contrasena(contrasena)
    longitud = len(normalizada)
    if not MIN_PUNTOS_CODIGO_CONTRASENA <= longitud <= MAX_PUNTOS_CODIGO_CONTRASENA:
        raise PasswordPolicyError(
            f"La contraseña debe tener entre {MIN_PUNTOS_CODIGO_CONTRASENA} y "
            f"{MAX_PUNTOS_CODIGO_CONTRASENA} caracteres"
        )
    return normalizada


def normalizar_correo(correo: str) -> str:
    return correo.strip().lower()


def normalizar_nombre(nombre: str | None) -> str | None:
    if nombre is None:
        return None
    normalizado = nombre.strip()
    if not 1 <= len(normalizado) <= 100:
        raise ValueError("El nombre debe tener entre 1 y 100 caracteres")
    return normalizado
