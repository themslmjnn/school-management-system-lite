from fastapi import status

from school_management_system_lite.core.exceptions.handlers import AppException


# HTTP400
class ExpiredEmailChangeTokenError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Expired email change token"
    error_code = "EXPIRED_EMAIL_CHANGE_TOKEN"


class InvalidEmailChangeTokenError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Invalid email change token"
    error_code = "INVALID_EMAIL_CHANGE_TOKEN"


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


class UserAlreadyInactiveError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "User is already inactive"
    error_code = "USER_ALREADY_INACTIVE"


class UserAlreadyActiveError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "User is already active"
    error_code = "USER_ALREADY_ACTIVE"


class UserPendingActivationError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Account status is pending activation"
    error_code = "USER_PENDING_ACTIVATION"


class UserGraduatedError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Account status is graduated"
    error_code = "USER_GRADUATED"


class EmailChangeRequestInProgressError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Email change request is already being processed"
    error_code = "EMAIL_CHANGE_REQUEST_IN_PROGRESS"


class ResendActivationEmailDenied(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Can not resend activation email to non pending activation users"
    error_code = "RESEND_ACTIVATION_EMAIL_DENIED"


# EXCEPTION HANDLERS
def handle_phone_number_integrity_error(constraint_name: str | None) -> None:
    if "uq_users_phone_number" == constraint_name:
        raise PhoneNumberAlreadyTakenError()


def handle_email_integrity_error(constraint_name: str | None) -> None:
    if "uq_users_email" == constraint_name:
        raise EmailAlreadyTakenError()


def handle_email_change_integrity_error(constraint_name: str | None) -> None:
    if constraint_name == "uq_user_email_changes_user_id":
        raise EmailChangeRequestInProgressError()
