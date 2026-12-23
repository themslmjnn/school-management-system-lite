from fastapi import status

from school_management_system_lite.core.exceptions.handlers import AppException


# HTTP404
class SubjectNotFoundError(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "Subject not found"
    error_code = "SUBJECT_NOT_FOUND"


# HTTP409
class SubjectCodeAlreadyTakenError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Subject with this code already exists"
    error_code = "SUBJECT_CODE_ALREADY_TAKEN"


class SubjectAlreadyArchivedError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Subject already archived"
    error_code = "SUBJECT_ALREADY_ARCHIVED"


class SubjectNotArchivedError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Subject not archived"
    error_code = "SUBJECT_NOT_ARCHIVED"


# EXCEPTION HANDLERS
def handle_subject_code_integrity_error(constraint_name: str | None) -> None:
    if constraint_name == "uq_subjects_code":
        raise SubjectCodeAlreadyTakenError()
