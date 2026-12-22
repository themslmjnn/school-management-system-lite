from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.academics.student_subject_enrollments.models import (
    StudentSubjectEnrollment,
)


async def get_enrollment(
    db_session: AsyncSession, group_id: int, student_id: int, subject_id: int
) -> StudentSubjectEnrollment | None:
    stmt = select(StudentSubjectEnrollment).where(
        StudentSubjectEnrollment.group_id == group_id,
        StudentSubjectEnrollment.student_id == student_id,
        StudentSubjectEnrollment.subject_id == subject_id,
        StudentSubjectEnrollment.withdrawn_at.is_(None),
    )

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()
