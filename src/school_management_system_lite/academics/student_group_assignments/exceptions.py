from fastapi import status

from school_management_system_lite.core.exceptions.exceptions import AppException


# HTTP409
class StudentAlreadyAssignedError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Student is already assigned to this group"
    error_code = "STUDENT_ALREADY_ASSIGNED"


class StudentNotAssignedToGroupError(AppException):
    status_code = 409
    detail = "Student is not assigned to this group"
    error_code = "STUDENT_NOT_ASSIGNED"


class GroupCapacityReachedError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Group has reached maximum capacity"
    error_code = "GROUP_CAPACITY_REACHED"
