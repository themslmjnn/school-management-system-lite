from collections.abc import Sequence

from sqlalchemy import Select, cast, select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.pagination.utils import paginate
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.groups.enums import GroupSortField
from school_management_system_lite.groups.models import Group
from school_management_system_lite.groups.schemas import GroupFilters


class GroupRepository:
    @staticmethod
    async def get_by_id(db_session: AsyncSession, group_id: int) -> Group | None:
        query = select(Group).where(Group.id == group_id)

        result = await db_session.execute(query)

        return result.scalar_one_or_none()

    @staticmethod
    async def get_groups(db_session: AsyncSession) -> Sequence[Group]:
        query = select(Group)

        result = await db_session.execute(query)

        return result.scalars().all()


def apply_filters(base_query: Select[Group], filters: GroupFilters) -> Select[Group]:
    if filters.name:
        base_query = base_query.where(
            Group.name.icontains(filters.name, autoescape=True)
        )
    if filters.academic_year:
        base_query = base_query.where(
            Group.academic_year.icontains(filters.academic_year, autoescape=True)
        )
    if filters.grade_level:
        base_query = base_query.where(Group.grade_level == filters.grade_level)

    return base_query


def apply_sorting(
    base_query: Select[Group], sort_by: GroupSortField, order: OrderBy
) -> Select[Group]:
    if sort_by not in GroupSortField:
        sort_by = GroupSortField.CREATED_AT

    sort_column = getattr(Group, sort_by)

    if order == OrderBy.DESC:
        return base_query.order_by(sort_column.desc(), Group.id.desc())

    return base_query.order_by(sort_column.asc(), Group.id.asc())


async def list_groups(
    db_session: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 10,
    filters: GroupFilters,
    sort_by: GroupFilters = GroupFilters.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
) -> tuple[Sequence[Group], int]:
    stmt = select(Group)

    stmt = apply_filters(stmt, filters)
    stmt = apply_sorting(stmt, sort_by, order)

    return await paginate(db_session, stmt, skip, limit)
