from collections.abc import Sequence

from sqlalchemy import RowMapping, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.academics.student_group_assignments.models import (
    StudentGroupAssignment,
)
from school_management_system_lite.users.models.user import User


async def count_active_students(db_session: AsyncSession, group_id: int) -> int:
    stmt = select(func.count()).where(
        StudentGroupAssignment.group_id == group_id,
        StudentGroupAssignment.unassigned_at.is_(None),
    )

    result = await db_session.execute(stmt)

    return result.scalar_one()


async def get_active_assignment(
    db_session: AsyncSession, student_id: int
) -> StudentGroupAssignment | None:
    stmt = select(StudentGroupAssignment).where(
        StudentGroupAssignment.student_id == student_id,
        StudentGroupAssignment.unassigned_at.is_(None),
    )

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def get_assignment(
    db_session: AsyncSession, group_id: int, student_id: int
) -> StudentGroupAssignment | None:
    stmt = select(StudentGroupAssignment).where(
        StudentGroupAssignment.group_id == group_id,
        StudentGroupAssignment.student_id == student_id,
        StudentGroupAssignment.unassigned_at.is_(None),
    )

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def list_group_students(
    db_session: AsyncSession, group_id: int
) -> Sequence[RowMapping]:
    stmt = (
        select(
            User.id,
            User.firstname,
            User.lastname,
            User.middlename,
            User.phone_number,
            User.status,
        )
        .select_from(User)
        .join(
            StudentGroupAssignment,
            StudentGroupAssignment.student_id == User.id,
        )
        .where(
            StudentGroupAssignment.group_id == group_id,
            StudentGroupAssignment.unassigned_at.is_(None),
        )
        .order_by(User.lastname.asc(), User.firstname.asc())
    )

    result = await db_session.execute(stmt)

    return result.mappings().all()
