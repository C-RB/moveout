from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.shared.database import get_session

router = APIRouter()


@router.get("/health")
def get_health(session: Session = Depends(get_session)):
    """#52. Sin autenticación; no expone secretos, usuarios ni topología."""
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse({"data": {"status": "unavailable"}}, status_code=503)
    return {"data": {"status": "ok"}}
