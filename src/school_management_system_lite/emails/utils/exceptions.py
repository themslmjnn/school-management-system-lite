from fastapi import status

from school_management_system_lite.core.exceptions.exceptions import AppException


# HTTP404
class EmailNotFoundError(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "Email not found"
    error_code = "EMAIL_NOT_FOUND"
