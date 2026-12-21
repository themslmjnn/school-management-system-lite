from fastapi import status

from school_management_system_lite.core.exceptions.handlers import AppException


# HTTP400
class InvalidPasswordError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Invalid password"
    error_code = "INVALID_PASSWORD"


class IncorrectCurrentPasswordError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Incorrect current password"
    error_code = "INCORRECT_CURRENT_PASSWORD"


class SamePasswordError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "New password should not match current one"
    error_code = "SAME_PASSWORD"


class InvalidActivationTokenError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Invalid activation token"
    error_code = "INVALID_ACTIVATION_TOKEN"


class ExpiredActivationTokenError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Expired activation token"
    error_code = "EXPIRED_ACTIVATION_TOKEN"


class InvalidPasswordResetTokenError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Invalid password reset token"
    error_code = "INVALID_PASSWORD_RESET_TOKEN"


class ExpiredPasswordResetTokenError(AppException):
    status_code = status.HTTP_400_BAD_REQUEST
    detail = "Expired password reset token"
    error_code = "EXPIRED_PASSWORD_RESET_TOKEN"


# HTTP401
class InvalidCredentialsError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    detail = "Invalid credentials"
    error_code = "INVALID_CREDENTIALS"


class InvalidAccessTokenError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    detail = "Invalid access token"
    error_code = "INVALID_ACCESS_TOKEN"


class ExpiredAccessTokenError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    detail = "Expired access token"
    error_code = "EXPIRED_ACCESS_TOKEN"


class UserInactiveError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    detail = "Account is inactive"
    error_code = "ACCOUNT_INACTIVE"


# HTTP409
class UserNotPendingActivationError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "User account is not pending activation"
    error_code = "USER_NOT_PENDING_ACTIVATION"


class ResendActivationEmailDeniedError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Can not resend activation email to non pending activation users"
    error_code = "RESEND_ACTIVATION_EMAIL_DENIED"
