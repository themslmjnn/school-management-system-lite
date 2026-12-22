from datetime import UTC, datetime

import structlog
from sqlalchemy import Sequence
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.academics.student_group_assignments import (
    repository as student_group_assignment_repository,
)
from school_management_system_lite.academics.student_group_assignments.exceptions import (
    GroupCapacityReachedError,
    StudentAlreadyAssignedError,
    StudentNotAssignedToGroupError,
)
from school_management_system_lite.academics.student_group_assignments.models import (
    StudentGroupAssignment,
)
from school_management_system_lite.groups import repository as group_repository
from school_management_system_lite.groups.utils.exceptions import (
    GroupAlreadyArchivedError,
    GroupNotFoundError,
)
from school_management_system_lite.users.repositories import user as user_repository
from school_management_system_lite.users.schemas.system_admin import (
    StudentResponseAdminBase,
)
from school_management_system_lite.users.utils.exceptions import UserNotFoundError

logger = structlog.get_logger(__name__)


async def assign_student_to_group(
    db_session: AsyncSession,
    actor_id: int,
    group_id: int,
    user_id: int,
) -> None:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise GroupNotFoundError()

    if group.is_archived:
        raise GroupAlreadyArchivedError("Cannot assign students to an archived group")

    student = await user_repository.get_by_id(db_session, user_id)
    if student is None:
        raise UserNotFoundError()

    existing_assignment = (
        await student_group_assignment_repository.get_active_assignment(
            db_session, student.id
        )
    )
    if existing_assignment is not None:
        raise StudentAlreadyAssignedError()

    student_count = await student_group_assignment_repository.count_active_students(
        db_session, group.id
    )
    if student_count >= group.max_capacity:
        raise GroupCapacityReachedError()

    assignment = StudentGroupAssignment(
        student_id=student.id,
        group_id=group.id,
    )

    db_session.add(assignment)
    await db_session.commit()

    logger.info(
        "student_assigned_to_group",
        group_id=group_id,
        student_id=group_id,
        assigned_by=actor_id,
    )


async def unassign_student_from_group(
    db_session: AsyncSession,
    actor_id: int,
    group_id: int,
    student_id: int,
) -> None:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise GroupNotFoundError()

    student = await user_repository.get_by_id(db_session, student_id)
    if student is None:
        raise UserNotFoundError()

    existing_assignment = await student_group_assignment_repository.get_assignment(
        db_session, group.id, student.id
    )
    if existing_assignment is None:
        raise StudentNotAssignedToGroupError()

    existing_assignment.unassigned_at = datetime.now(UTC)

    await db_session.commit()

    logger.info(
        "student_unassigned_from_group",
        group_id=group_id,
        student_credentials_id=student_id,
        unassigned_by=actor_id,
    )


async def list_group_students(
    db_session: AsyncSession, group_id: int
) -> Sequence[StudentResponseAdminBase]:
    group = await group_repository.get_by_id(db_session, group_id)
    if group is None:
        raise GroupNotFoundError()

    students = await student_group_assignment_repository.list_group_students(
        db_session, group_id
    )

    return [StudentResponseAdminBase.model_validate(student) for student in students]
