import uuid

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from app.modules.rules.domain.entities import Rule, RuleValues
from app.modules.rules.infrastructure.models import RuleRow


def _to_entity(row: RuleRow) -> Rule:
    values = RuleValues(
        type=row.tipo_regla,
        app_packages=[app.paquete_app for app in row.apps],
        enabled=row.habilitada,
        max_minutes=row.minutos_maximos,
        rest_minutes=row.minutos_descanso,
        max_usage_minutes=row.minutos_uso_maximo,
        window_minutes=row.minutos_ventana,
    )
    return Rule(
        id=row.regla_id,
        user_id=row.usuario_id,
        values=values,
        version=row.version_registro,
        updated_at=row.fecha_actualizacion,
    )


class SqlRuleRepository:
    def __init__(self, session: Session):
        self._session = session

    def find(
        self,
        user_id: uuid.UUID,
        enabled: bool | None,
        after: tuple[str, uuid.UUID] | None,
        limit: int,
    ) -> list[Rule]:
        # Las eliminadas siguen en la tabla porque las referencian intervenciones históricas.
        query = select(RuleRow).where(
            RuleRow.usuario_id == user_id, RuleRow.fecha_eliminacion.is_(None)
        )
        if enabled is not None:
            query = query.where(RuleRow.habilitada == enabled)
        if after is not None:
            query = query.where(tuple_(RuleRow.tipo_regla, RuleRow.regla_id) > after)
        query = query.order_by(RuleRow.tipo_regla, RuleRow.regla_id).limit(limit)
        return [_to_entity(row) for row in self._session.scalars(query)]
