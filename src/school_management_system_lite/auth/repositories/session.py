from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.session import UserSession


async def get_by_id(db_session: AsyncSession, session_id: int) -> UserSession | None:
    stmt = select(UserSession).where(UserSession.id == session_id)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def get_by_user_id(db_session: AsyncSession, user_id: int) -> UserSession | None:
    stmt = select(UserSession).where(UserSession.user_id == user_id)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def increment_access_token_version(
    db_session: AsyncSession, user_id: int
) -> None:
    stmt = (
        update(UserSession)
        .where(UserSession.user_id == user_id)
        .values(access_token_version=UserSession.access_token_version + 1)
    )

    await db_session.execute(stmt)


async def upsert_or_increment_access_token_version(
    db_session: AsyncSession,
    user_id: int,
) -> UserSession:
    stmt = insert(UserSession).values(
        user_id=user_id,
        access_token_version=1,
    )

    stmt = stmt.on_conflict_do_update(
        index_elements=[UserSession.user_id],
        set_={
            "access_token_version": (UserSession.access_token_version + 1),
            "updated_at": datetime.now(UTC),
        },
    ).returning(UserSession)

    result = await db_session.execute(stmt.execution_options(populate_existing=True))

    return result.scalar_one()
