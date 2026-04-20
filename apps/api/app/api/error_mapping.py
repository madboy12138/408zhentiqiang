from fastapi import HTTPException

from app.services.service_errors import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
    PayloadTooLargeError,
    ServiceError,
    UpstreamServiceError,
    ValidationError,
)


def to_http_exception(error: ServiceError) -> HTTPException:
    if isinstance(error, ValidationError):
        return HTTPException(status_code=400, detail=error.detail)
    if isinstance(error, AuthenticationError):
        return HTTPException(status_code=401, detail=error.detail)
    if isinstance(error, AuthorizationError):
        return HTTPException(status_code=403, detail=error.detail)
    if isinstance(error, NotFoundError):
        return HTTPException(status_code=404, detail=error.detail)
    if isinstance(error, ConflictError):
        return HTTPException(status_code=409, detail=error.detail)
    if isinstance(error, PayloadTooLargeError):
        return HTTPException(status_code=413, detail=error.detail)
    if isinstance(error, UpstreamServiceError):
        return HTTPException(status_code=502, detail=error.detail)
    return HTTPException(status_code=500, detail="服务器开小差了，请稍后重试")
