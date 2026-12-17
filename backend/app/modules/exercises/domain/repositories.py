import uuid
from dataclasses import dataclass
from typing import Protocol

from app.modules.exercises.domain.entities import Exercise, Preference, PreferenceValues


@dataclass(frozen=True)
class CatalogFilter:
    user_id: uuid.UUID
    only_excluded: bool = False
    difficulty: int | None = None
    requires_camera: bool | None = None
    categories: set[str] | None = None
    pause_type: str | None = None


class ExerciseRepository(Protocol):
    def find_published(
        self, criteria: CatalogFilter, after: tuple[str, uuid.UUID] | None, limit: int
    ) -> list[Exercise]: ...

    def get_published(self, exercise_id: uuid.UUID) -> Exercise | None: ...


class ContextRepository(Protocol):

    def categories_of(self, user_id: uuid.UUID, context_id: uuid.UUID) -> set[str] | None:
        """None si el contexto no existe o es de otra persona."""

    def ids_by_category(self, user_id: uuid.UUID) -> dict[str, list[uuid.UUID]]: ...


class PreferenceRepository(Protocol):
    def get(self, user_id: uuid.UUID, exercise_id: uuid.UUID) -> Preference | None: ...

    def find(self, user_id: uuid.UUID) -> list[Preference]:
        """Todas las preferencias guardadas de la persona, por ejercicio."""

    def create(self, user_id: uuid.UUID, exercise_id: uuid.UUID, values: PreferenceValues) -> bool:
        """False si ya existía."""

    def replace(
        self,
        user_id: uuid.UUID,
        exercise_id: uuid.UUID,
        values: PreferenceValues,
        expected_version: int,
    ) -> bool:
        """False si la versión ya cambió."""

    def incrementar_configuracion(self, user_id: uuid.UUID) -> None:
        """Sube la versión de configuración que el cliente compara al sincronizar."""
