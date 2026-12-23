from fastapi import status

from school_management_system_lite.core.exceptions.handlers import AppException


# HTTP404
class GroupNotFoundError(AppException):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "Group not found"
    error_code = "GROUP_NOT_FOUND"


# HTTP409
class GroupAlreadyExistsError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Group with this name and academic year already exists"
    error_code = "GROUP_ALREADY_EXISTS"


class GroupAlreadyArchivedError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Group is already archived"
    error_code = "GROUP_ALREADY_ARCHIVED"


class GroupNotArchivedError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Group is not archived"
    error_code = "GROUP_NOT_ARCHIVED"


# EXCEPTION HANDLERS
def handle_duplicate_group_integrity_error(constraint_name: str | None) -> None:
    if constraint_name == "uq_groups_name_academic_year":
        raise GroupAlreadyExistsError()
