from collections.abc import Sequence

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession


async def paginate[T](
    db_session: AsyncSession,
    stmt: Select[tuple[T]],
    skip: int,
    limit: int,
) -> tuple[Sequence[T], int]:
    count_result = await db_session.execute(
        select(func.count()).select_from(stmt.order_by(None).subquery())
    )

    total = count_result.scalar_one()

    result = await db_session.execute(stmt.offset(skip).limit(limit))

    return result.scalars().all(), total
