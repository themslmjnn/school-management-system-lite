from fastapi import status


class AppException(Exception):
    """
    Base class for expected application errors.

    Subclasses override the class attributes. `detail` and `headers` can also
    be overridden per raise: UserNotFoundError("No user with id 5").
    """

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    error_code: str = "INTERNAL_SERVER_ERROR"
    detail: str = "Internal server error"
    headers: dict[str, str] | None = None

    def __init__(
        self,
        detail: str | None = None,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        if detail is not None:
            self.detail = detail

        if headers is not None:
            self.headers = headers

        super().__init__(self.detail)


class AccessDeniedError(AppException):
    status_code = status.HTTP_403_FORBIDDEN
    detail = "Access denied"
    error_code = "ACCESS_DENIED"


class EmailDeliveryError(AppException):
    status_code = status.HTTP_502_BAD_GATEWAY
    detail = "Email delivery failed"
    error_code = "EMAIL_DELIVERY_FAILED"
