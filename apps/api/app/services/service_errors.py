class ServiceError(Exception):
    def __init__(self, detail):
        self.detail = detail
        super().__init__(detail if isinstance(detail, str) else repr(detail))


class ValidationError(ServiceError):
    pass


class AuthenticationError(ServiceError):
    pass


class AuthorizationError(ServiceError):
    pass


class NotFoundError(ServiceError):
    pass


class ConflictError(ServiceError):
    pass


class UpstreamServiceError(ServiceError):
    pass


class PayloadTooLargeError(ServiceError):
    pass
