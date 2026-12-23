from collections.abc import Sequence

from sqlalchemy import Select, String, cast, select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.pagination.utils import paginate
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.schemas.director import UserFiltersDirector
from school_management_system_lite.users.schemas.system_admin import (
    UserFiltersAdmin,
)
from school_management_system_lite.users.utils.enums import UserRole, UserSortField


async def get_by_id(
    db_session: AsyncSession,
    *,
    user_id: int,
    excluded_roles: frozenset[UserRole] | None = None,
    allowed_roles: frozenset[UserRole] | None = None,
    lock_row: bool = False,
) -> User | None:
    stmt = select(User).where(User.id == user_id)

    if excluded_roles is not None:
        stmt = stmt.where(User.role.not_in(excluded_roles))
    if allowed_roles is not None:
        stmt = stmt.where(User.role.in_(allowed_roles))

    if lock_row:
        stmt = stmt.with_for_update()

    result = await db_session.execute(stmt.execution_options(populate_existing=True))

    return result.scalar_one_or_none()


async def get_by_email(
    db_session: AsyncSession,
    email: str,
    *,
    lock_key_share: bool = False,
) -> User | None:
    stmt = select(User).where(User.email == email)

    if lock_key_share:
        stmt = stmt.with_for_update(read=True, key_share=True)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def get_by_id_for_share(db_session: AsyncSession, user_id: int) -> User | None:
    stmt = (
        select(User)
        .where(User.id == user_id)
        .with_for_update(read=True)
        .execution_options(populate_existing=True)
    )

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


def apply_filters(
    base_query: Select[User],
    filters: UserFiltersDirector | UserFiltersAdmin,
) -> Select[User]:
    if filters.first_name:
        base_query = base_query.where(
            User.first_name.icontains(filters.first_name, autoescape=True)
        )
    if filters.last_name:
        base_query = base_query.where(
            User.last_name.icontains(filters.last_name, autoescape=True)
        )
    if filters.phone_number:
        base_query = base_query.where(
            User.phone_number.icontains(filters.phone_number, autoescape=True)
        )

    if isinstance(filters, UserFiltersAdmin) and filters.email:
        base_query = base_query.where(
            User.email.icontains(filters.email, autoescape=True)
        )

    return base_query


def apply_sorting(
    base_query: Select[User],
    sort_by: UserSortField,
    order: OrderBy,
) -> Select[User]:
    if sort_by not in UserSortField:
        sort_by = UserSortField.CREATED_AT

    sort_column = getattr(User, sort_by)

    if sort_by == UserSortField.STATUS:
        sort_column = cast(sort_column, String)

    if order == OrderBy.DESC:
        return base_query.order_by(sort_column.desc(), User.id.desc())

    return base_query.order_by(sort_column.asc(), User.id.asc())


async def list_users(
    db_session: AsyncSession,
    *,
    excluded_roles: frozenset[UserRole] | None = None,
    allowed_roles: frozenset[UserRole] | None = None,
    skip: int = 0,
    limit: int = 10,
    filters: UserFiltersDirector | UserFiltersAdmin,
    sort_by: UserSortField = UserSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
) -> tuple[Sequence[User], int]:
    stmt = select(User).where(User.role != UserRole.SYSTEM_ADMIN)

    if excluded_roles is not None:
        stmt = stmt.where(User.role.not_in(excluded_roles))
    if allowed_roles is not None:
        stmt = stmt.where(User.role.in_(allowed_roles))

    stmt = apply_filters(stmt, filters)
    stmt = apply_sorting(stmt, sort_by, order)

    return await paginate(db_session, stmt, skip, limit)
