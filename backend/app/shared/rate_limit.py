import hashlib
import hmac
import threading
import time
from collections import deque

from app.shared.errors import ApiError


class ProcessRateLimiter:
    """Límite local de respaldo; producción también requiere control en el borde."""

    def __init__(self, secret: str):
        self._secret = secret.encode("utf-8")
        self._intentos: dict[tuple[str, str], tuple[deque[float], int]] = {}
        self._candado = threading.Lock()

    def verificar(
        self,
        categoria: str,
        identificador: str,
        *,
        limite: int,
        ventana_segundos: int,
    ) -> None:
        resumen = hmac.new(
            self._secret,
            f"{categoria}:{identificador}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        clave = (categoria, resumen)
        ahora = time.monotonic()

        with self._candado:
            intentos, ventana_guardada = self._intentos.setdefault(
                clave, (deque(), ventana_segundos)
            )
            ventana_guardada = max(ventana_guardada, ventana_segundos)
            self._intentos[clave] = (intentos, ventana_guardada)
            inicio_ventana = ahora - ventana_guardada
            while intentos and intentos[0] <= inicio_ventana:
                intentos.popleft()

            if len(intentos) >= limite:
                reintentar_en = max(1, int(intentos[0] + ventana_guardada - ahora + 0.999))
                raise ApiError(
                    429,
                    "RATE_LIMITED",
                    headers={"Retry-After": str(reintentar_en)},
                )

            intentos.append(ahora)
            if len(self._intentos) > 10_000:
                self._limpiar_vencidos(ahora)

    def limpiar(self) -> None:
        with self._candado:
            self._intentos.clear()

    def _limpiar_vencidos(self, ahora: float) -> None:
        for clave, (intentos, ventana_segundos) in list(self._intentos.items()):
            while intentos and intentos[0] <= ahora - ventana_segundos:
                intentos.popleft()
            if not intentos:
                del self._intentos[clave]
