from fastapi import status

from school_management_system_lite.core.exceptions.exceptions import AppException


class StudentAlreadyHasActiveAssignmentInSubjectError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Student already has active enrollment in this subject"
    error_code = "STUDENT_HAS_ACTIVE_ASSIGNMENT"


class StudentNotEnrolledInSubjectError(AppException):
    status_code = status.HTTP_409_CONFLICT
    detail = "Student not enrolled in this subject"
    error_code = "STUDENT_NOT_ENROLLED_IN_SUBJECT"


def handle_subject_enrollment_integrity_error(constraint_name: str | None) -> None:
    if constraint_name == "ix_one_active_enrollment_per_student_subject_group":
        raise StudentAlreadyHasActiveAssignmentInSubjectError()
