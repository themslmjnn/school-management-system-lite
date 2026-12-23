from collections.abc import Sequence

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.pagination.utils import paginate
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.subjects.models import Subject
from school_management_system_lite.subjects.schemas import SubjectFilters
from school_management_system_lite.subjects.utils.enums import SubjectSortField


async def get_by_id(db_session: AsyncSession, subject_id: int) -> Subject | None:
    stmt = select(Subject).where(Subject.id == subject_id)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


def apply_filters(
    base_stmt: Select[Subject], filters: SubjectFilters
) -> Select[Subject]:
    if filters.name:
        base_stmt = base_stmt.where(
            Subject.name.icontains(filters.name, autoescape=True)
        )
    if filters.code:
        base_stmt = base_stmt.where(
            Subject.code.icontains(filters.code, autoescape=True)
        )

    return base_stmt


def apply_sorting(
    base_stmt: Select[Subject],
    sort_by: SubjectSortField,
    order: OrderBy,
) -> Select[Subject]:
    if sort_by not in SubjectSortField:
        sort_by = SubjectSortField.CREATED_AT

    sort_column = getattr(Subject, sort_by)

    if order == OrderBy.DESC:
        return base_stmt.order_by(sort_column.desc(), Subject.id.desc())

    return base_stmt.order_by(sort_column.asc(), Subject.id.asc())


async def list_subjects(
    db_session: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 10,
    filters: SubjectFilters,
    sort_by: SubjectSortField = SubjectSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
) -> tuple[Sequence[Subject], int]:
    stmt = select(Subject)

    stmt = apply_filters(stmt, filters)
    stmt = apply_sorting(stmt, sort_by, order)

    return await paginate(db_session, stmt, skip, limit)
