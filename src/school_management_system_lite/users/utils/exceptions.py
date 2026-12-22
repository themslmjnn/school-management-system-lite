from fastapi import status

from school_management_system_lite.core.exceptions.handlers import AppException


# HTTP400
class InvalidEmailChangeTokenError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Invalid email change token"
    error_code = "INVALID_EMAIL_CHANGE_TOKEN"


class ExpiredEmailChangeTokenError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Expired email change token"
    error_code = "EXPIRED_EMAIL_CHANGE_TOKEN"


# HTTP404
class UserNotFoundError(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "User not found"
    error_code = "USER_NOT_FOUND"


# HTTP409
class PhoneNumberAlreadyTakenError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Phone number is already taken"
    error_code = "PHONE_NUMBER_ALREADY_TAKEN"


class EmailAlreadyTakenError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Email is already taken"
    error_code = "EMAIL_ALREADY_TAKEN"


class AccountAlreadyInactiveError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Account is already inactive"
    error_code = "ACCOUNT_ALREADY_INACTIVE"


class AccountAlreadyActiveError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Account is already active"
    error_code = "ACCOUNT_ALREADY_ACTIVE"


class AccountPendingActivationError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Account is pending activation"
    error_code = "ACCOUNT_PENDING_ACTIVATION"


# EXCEPTION HANDLERS
def handle_phone_number_integrity_error(constraint_name: str | None) -> None:
    if constraint_name == "uq_users_phone_number":
        raise PhoneNumberAlreadyTakenError()


def handle_email_integrity_error(constraint_name: str | None) -> None:
    if constraint_name == "uq_users_email":
        raise EmailAlreadyTakenError()
