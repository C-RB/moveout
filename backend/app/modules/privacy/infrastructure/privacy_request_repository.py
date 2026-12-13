import uuid

from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app.modules.privacy.domain.entities import PrivacyRequest, PrivacyRequestValues
from app.modules.privacy.infrastructure.models import PrivacyRequestRow
from app.shared.models import IdempotentOperationRow

OPERATION_TYPE = "PRIVACY_REQUEST_CREATE"


def _to_entity(row: PrivacyRequestRow) -> PrivacyRequest:
    return PrivacyRequest(
        id=row.solicitud_privacidad_id,
        user_id=row.usuario_id,
        values=PrivacyRequestValues(
            type=row.tipo_solicitud,
            details=row.detalles,
            new_email=row.correo_nuevo,
            new_name=row.nombre_nuevo,
        ),
        status=row.estado_solicitud,
        requested_at=row.fecha_solicitud,
        completed_at=row.fecha_completado,
        download_url=row.url_descarga,
        download_expires_at=row.fecha_expiracion_descarga,
    )


class SqlPrivacyRequestRepository:
    def __init__(self, session: Session):
        self._session = session

    def lock_user(self, user_id: uuid.UUID) -> None:
        self._session.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(str(user_id), 0))))

    def get(self, user_id: uuid.UUID, request_id: uuid.UUID) -> PrivacyRequest | None:
        row = self._session.get(PrivacyRequestRow, request_id, populate_existing=True)
        if row is None or row.usuario_id != user_id:
            return None
        return _to_entity(row)

    def get_by_operation(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> PrivacyRequest | None:
        operation = self._session.get(IdempotentOperationRow, (user_id, operation_id))
        if operation is None or operation.tipo_operacion != OPERATION_TYPE:
            return None
        return self.get(user_id, operation.recurso_id)

    def operation_exists(self, user_id: uuid.UUID, operation_id: uuid.UUID) -> bool:
        return self._session.get(IdempotentOperationRow, (user_id, operation_id)) is not None

    def add(self, request: PrivacyRequest, operation_id: uuid.UUID) -> None:
        # El estado y la fecha de solicitud los pone la base (DEFAULT 'RECEIVED' y now()).
        self._session.execute(
            insert(PrivacyRequestRow).values(
                solicitud_privacidad_id=request.id,
                usuario_id=request.user_id,
                tipo_solicitud=request.values.type,
                detalles=request.values.details,
                correo_nuevo=request.values.new_email,
                nombre_nuevo=request.values.new_name,
            )
        )
        self._session.execute(
            insert(IdempotentOperationRow).values(
                usuario_id=request.user_id,
                operacion_id=operation_id,
                tipo_operacion=OPERATION_TYPE,
                recurso_id=request.id,
            )
        )
        self._session.flush()
