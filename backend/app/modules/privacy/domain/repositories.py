import uuid
from datetime import datetime
from typing import Protocol

from app.modules.privacy.domain.entities import ConsentEvent, Notices, PrivacyRequest, Purpose, Terms


class PrivacyRequestRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None:
        """Hasta el commit, otra petición de la misma persona espera."""

    def get(self, user_id: uuid.UUID, request_id: uuid.UUID) -> PrivacyRequest | None: ...

    def get_by_operation(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> PrivacyRequest | None: ...

    def operation_exists(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> bool: ...

    def add(self, request: PrivacyRequest, operation_id: uuid.UUID) -> None: ...


class ConsentRepository(Protocol):
    def lock_user(self, user_id: uuid.UUID) -> None: ...

    def vigentes(self, user_id: uuid.UUID, finalidad: str | None = None) -> list[ConsentEvent]: ...

    def insertar(self, evento: ConsentEvent) -> datetime | None:
        """Devuelve la recepción si se insertó una versión conocida con UUID nuevo."""

    def buscar(self, event_id: uuid.UUID) -> tuple[ConsentEvent, datetime | None] | None: ...

    def desactivar_ubicacion(self, user_id: uuid.UUID) -> None: ...

    def retirar_seleccion_anterior(self, user_id: uuid.UUID) -> None: ...


class NoticeRepository(Protocol):
    def terminos(self) -> Terms | None:
        """Los términos vigentes (los más recientes publicados)."""

    def finalidades(self) -> list[Purpose]:
        """La versión más reciente de cada finalidad, con sus tipos de dato."""
