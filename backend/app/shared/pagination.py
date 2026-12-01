"""Paginación por cursor opaco sobre el par (nombre, id)."""
import base64
import binascii
import json
import uuid

from app.shared.errors import ApiError

DEFAULT_LIMIT = 20
MAX_LIMIT = 100


def encode_cursor(name: str, item_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(json.dumps([name, str(item_id)]).encode()).decode()


def decode_cursor(cursor: str) -> tuple[str, uuid.UUID]:
    try:
        name, item_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        return str(name), uuid.UUID(item_id)
    except (binascii.Error, ValueError, TypeError, AttributeError):
        raise ApiError(400, "INVALID_CURSOR")
