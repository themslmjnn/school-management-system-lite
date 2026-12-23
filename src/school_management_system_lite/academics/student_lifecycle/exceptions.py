from fastapi import status

from school_management_system_lite.core.exceptions.exceptions import AppException


# HTTP409
class UserAlreadyGraduatedError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "User is already graduated"
    error_code = "USER_ALREADY_GRADUATED"


class UserAlreadyWithdrawnError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "User is already withdrawn"
    error_code = "USER_ALREADY_WITHDRAWN"


class UserAlreadyExpelledError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "User is already expelled"
    error_code = "USER_ALREADY_EXPELLED"
