from uuid import UUID

from fastapi import status

from app.core.errors import api_error


def coerce_uuid(value, *, code: str, message: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise api_error(status.HTTP_422_UNPROCESSABLE_ENTITY, code, message) from exc
