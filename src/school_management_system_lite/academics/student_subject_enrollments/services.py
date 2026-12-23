from datetime import UTC, datetime

import structlog
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.academics.student_subject_enrollments import (
    repository as academics_repository,
)
from school_management_system_lite.academics.student_subject_enrollments import (
    schemas as academics_schemas,
)
from school_management_system_lite.academics.student_subject_enrollments.exceptions import (
    StudentNotEnrolledInSubjectError,
    handle_subject_enrollment_integrity_error,
)
from school_management_system_lite.academics.student_subject_enrollments.models import (
    StudentSubjectEnrollment,
)
from school_management_system_lite.core.utils.helpers import (
    get_integrity_error_constraint_name,
)
from school_management_system_lite.groups import repository as group_repository
from school_management_system_lite.groups.utils.exceptions import GroupNotFoundError
from school_management_system_lite.subjects import repository as subject_repository
from school_management_system_lite.subjects.utils.exceptions import SubjectNotFoundError
from school_management_system_lite.users.repositories import user as user_repository
from school_management_system_lite.users.utils.exceptions import UserNotFoundError

logger = structlog.get_logger(__name__)


async def enroll_student_in_subject(
    db_session: AsyncSession,
    *,
    actor_id: int,
    target_user_id: int,
    group_id: int,
    payload: academics_schemas.CreateSubjectEnrollmentAdmin,
) -> academics_schemas.SubjectEnrollmentResponseAdminDetailed:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise GroupNotFoundError()

    student = await user_repository.get_by_id(db_session, target_user_id)
    if student is None:
        raise UserNotFoundError()

    subject = await subject_repository.get_by_id(db_session, payload.subject_id)
    if subject is None:
        raise SubjectNotFoundError()

    try:
        new_subject_enrollment = StudentSubjectEnrollment(
            student_id=target_user_id,
            group_id=group_id,
            subject_id=payload.subject_id,
            created_by=actor_id,
        )

        db_session.add(new_subject_enrollment)
        await db_session.commit()
        await db_session.refresh()

    except IntegrityError as exc:
        await db_session.rollback()

        constraint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "subject_enrollment_failed",
            actor_id=actor_id,
            failure_reason="integrity_error",
            constraint_name=constraint_name,
        )

        handle_subject_enrollment_integrity_error(constraint_name)

        raise

    logger.info(
        "student_enrolled_in_subject",
        actor_id=actor_id,
        student_id=target_user_id,
        subject_id=payload.subject_id,
    )

    return new_subject_enrollment


async def unenroll_student_from_subject(
    db_session: AsyncSession,
    *,
    actor_id: int,
    target_user_id: int,
    group_id: int,
    subject_id: int,
) -> None:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise GroupNotFoundError()

    student = await user_repository.get_by_id(db_session, target_user_id)
    if student is None:
        raise UserNotFoundError()

    subject = await subject_repository.get_by_id(db_session, subject_id)
    if subject is None:
        raise SubjectNotFoundError()

    existing_assignment = await academics_repository.get_enrollment(
        db_session, group_id, target_user_id, subject_id
    )
    if existing_assignment is None:
        raise StudentNotEnrolledInSubjectError()

    existing_assignment.withdrawn_at = datetime.now(UTC)

    await db_session.commit()

    logger.info(
        "student_unenrolled_from_subject",
        actor_id=actor_id,
        student_id=target_user_id,
        subject_id=subject_id,
    )
