from collections.abc import Sequence

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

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
