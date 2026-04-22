from fastapi import HTTPException


def api_error(
    status_code: int,
    code: str,
    message: str,
    *,
    field: str | None = None,
) -> HTTPException:
    detail: dict = {"code": code, "message": message}
    if field:
        detail["field"] = field
    return HTTPException(status_code=status_code, detail=detail)
