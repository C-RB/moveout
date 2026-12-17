import os
import time
import uuid

import jwt
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.main import app
from app.shared.auth import current_user_id
from app.shared.database import get_session
from app.shared.error_handlers import install_error_handlers


def protected_client(token: str | None = None) -> TestClient:
    protected_app = FastAPI()
    install_error_handlers(protected_app)

    @protected_app.get("/protected")
    def protected(user_id=Depends(current_user_id)):
        return {}

    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return TestClient(protected_app, headers=headers)


def test_health_ok():
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"data": {"status": "ok"}}


def test_health_503_sin_base_de_datos():
    unreachable = create_engine("postgresql+psycopg://x:x@localhost:1/x")
    app.dependency_overrides[get_session] = lambda: Session(unreachable)
    try:
        response = TestClient(app).get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"data": {"status": "unavailable"}}


def test_sin_token_responde_401_con_el_formato_comun():
    response = protected_client().get("/protected")

    assert response.status_code == 401
    error = response.json()["error"]
    assert error["code"] == "UNAUTHENTICATED"
    assert set(error) == {"code", "message", "details", "request_id"}


def test_token_sin_vencimiento_responde_401():
    token = jwt.encode({"sub": str(uuid.uuid4())}, os.environ["JWT_SECRET"], algorithm="HS256")

    assert protected_client(token).get("/protected").status_code == 401


def test_token_sin_identificador_de_sesion_responde_401():
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": int(time.time()) + 900},
        os.environ["JWT_SECRET"],
        algorithm="HS256",
    )

    assert protected_client(token).get("/protected").status_code == 401


def test_token_con_sesion_inexistente_responde_401():
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "sid": str(uuid.uuid4()),
            "exp": int(time.time()) + 900,
        },
        os.environ["JWT_SECRET"],
        algorithm="HS256",
    )

    assert protected_client(token).get("/protected").status_code == 401
