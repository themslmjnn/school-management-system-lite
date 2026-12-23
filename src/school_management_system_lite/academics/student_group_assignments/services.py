from datetime import UTC, datetime

import structlog
from sqlalchemy import Sequence
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.academics.student_group_assignments import (
    exceptions as academics_exceptions,
)
from school_management_system_lite.academics.student_group_assignments import (
    repository as academics_repository,
)
from school_management_system_lite.academics.student_group_assignments.models import (
    StudentGroupAssignment,
)
from school_management_system_lite.groups import repository as group_repository
from school_management_system_lite.groups.utils import exceptions as group_exceptions
from school_management_system_lite.users.repositories import user as user_repository
from school_management_system_lite.users.schemas import system_admin as user_schemas
from school_management_system_lite.users.utils import exceptions as user_exceptions

logger = structlog.get_logger(__name__)


async def assign_student_to_group(
    db_session: AsyncSession,
    *,
    actor_id: int,
    target_user_id: int,
    group_id: int,
) -> None:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise group_exceptions.GroupNotFoundError()

    if group.is_archived:
        raise group_exceptions.GroupAlreadyArchivedError(
            "Cannot assign students to an archived group"
        )

    student = await user_repository.get_by_id(db_session, target_user_id)
    if student is None:
        raise user_exceptions.UserNotFoundError()

    existing_assignment = await academics_repository.get_active_assignment(
        db_session, student.id
    )
    if existing_assignment is not None:
        raise academics_exceptions.StudentAlreadyAssignedError()

    student_count = await academics_repository.count_active_students(
        db_session, group.id
    )
    if student_count >= group.max_capacity:
        raise academics_exceptions.GroupCapacityReachedError()

    assignment = StudentGroupAssignment(
        student_id=student.id,
        group_id=group.id,
    )

    db_session.add(assignment)
    await db_session.commit()

    logger.info(
        "student_assigned_to_group",
        actor_id=actor_id,
        target_user_id=target_user_id,
        group_id=group_id,
    )


async def unassign_student_from_group(
    db_session: AsyncSession,
    *,
    actor_id: int,
    target_user_id: int,
    group_id: int,
) -> None:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise group_exceptions.GroupNotFoundError()

    student = await user_repository.get_by_id(db_session, target_user_id)
    if student is None:
        raise user_exceptions.UserNotFoundError()

    existing_assignment = await academics_repository.get_assignment(
        db_session, group.id, student.id
    )
    if existing_assignment is None:
        raise academics_exceptions.StudentNotAssignedToGroupError()

    existing_assignment.unassigned_at = datetime.now(UTC)

    await db_session.commit()

    logger.info(
        "student_unassigned_from_group",
        actor_id=actor_id,
        target_user_id=target_user_id,
        group_id=group_id,
    )


async def list_group_students(
    db_session: AsyncSession, group_id: int
) -> Sequence[user_schemas.StudentResponseAdminBase]:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise group_exceptions.GroupNotFoundError()

    students = await academics_repository.list_group_students(db_session, group_id)

    return [
        user_schemas.StudentResponseAdminBase.model_validate(student)
        for student in students
    ]
