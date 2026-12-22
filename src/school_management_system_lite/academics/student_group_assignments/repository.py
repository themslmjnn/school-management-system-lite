from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.academics.student_group_assignments.models import (
    StudentGroupAssignment,
)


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
