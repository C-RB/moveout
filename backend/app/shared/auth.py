import uuid
from datetime import datetime, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.shared.config import settings
from app.shared.database import get_session

_bearer = HTTPBearer(auto_error=False)


def current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: Session = Depends(get_session),
) -> uuid.UUID:
    if credentials is None:
        raise HTTPException(401)
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub", "sid"]},
        )
        usuario_id = uuid.UUID(payload["sub"])
        sesion_id = uuid.UUID(payload["sid"])
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(401)

    sesion_activa = session.scalar(
        text(
            """SELECT 1 FROM sesion
               WHERE sesion_id = :sesion_id
                 AND usuario_id = :usuario_id
                 AND fecha_revocacion IS NULL
                 AND fecha_expiracion > :ahora"""
        ),
        {
            "sesion_id": sesion_id,
            "usuario_id": usuario_id,
            "ahora": datetime.now(timezone.utc),
        },
    )
    if sesion_activa is None:
        raise HTTPException(401)
    return usuario_id
