import hashlib
import json
import uuid
from dataclasses import astuple

from sqlalchemy import insert, select, text, tuple_
from sqlalchemy.orm import Session

from app.modules.rules.domain.entities import Rule, RuleValues
from app.modules.rules.infrastructure.models import RuleAppRow, RuleRow
from app.shared.database import bloquear_usuario
from app.shared.models import IdempotentOperationRow

OPERATION_TYPE = "RULE_CREATE"


def _huella_creacion(values: RuleValues) -> bytes:
    # Las apps llegan ordenadas, así que el mismo cuerpo produce siempre la misma huella.
    return hashlib.sha256(json.dumps(astuple(values)).encode()).digest()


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

    def lock_user(self, user_id: uuid.UUID) -> None:
        bloquear_usuario(self._session, user_id)

    def incrementar_configuracion(self, user_id: uuid.UUID) -> None:
        self._session.execute(text("SELECT incrementar_configuracion(:usuario)"), {"usuario": user_id})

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

    def get(self, user_id: uuid.UUID, rule_id: uuid.UUID) -> Rule | None:
        row = self._session.get(RuleRow, rule_id, populate_existing=True)
        if row is None or row.usuario_id != user_id or row.fecha_eliminacion is not None:
            return None
        return _to_entity(row)

    def buscar_creacion(
        self, user_id: uuid.UUID, operation_id: uuid.UUID, values: RuleValues
    ) -> tuple[uuid.UUID, bool] | None:
        operacion = self._session.get(IdempotentOperationRow, (user_id, operation_id))
        if operacion is None:
            return None
        coincide = (
            operacion.tipo_operacion == OPERATION_TYPE
            and operacion.huella == _huella_creacion(values)
        )
        return operacion.recurso_id, coincide

    def add(self, rule: Rule, operation_id: uuid.UUID) -> None:
        # La fecha y la versión las pone la base (DEFAULT now() y DEFAULT 1).
        values = rule.values
        self._session.execute(
            insert(RuleRow).values(
                regla_id=rule.id,
                usuario_id=rule.user_id,
                tipo_regla=values.type,
                habilitada=values.enabled,
                minutos_maximos=values.max_minutes,
                minutos_descanso=values.rest_minutes,
                minutos_uso_maximo=values.max_usage_minutes,
                minutos_ventana=values.window_minutes,
            )
        )
        self._session.execute(
            insert(RuleAppRow),
            [{"regla_id": rule.id, "paquete_app": app} for app in values.app_packages],
        )
        self._session.execute(
            insert(IdempotentOperationRow).values(
                usuario_id=rule.user_id,
                operacion_id=operation_id,
                tipo_operacion=OPERATION_TYPE,
                recurso_id=rule.id,
                huella=_huella_creacion(values),
            )
        )
        self._session.flush()
