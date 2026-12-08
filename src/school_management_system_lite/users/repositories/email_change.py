from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from school_management_system_lite.users.models.email_change import UserEmailChange
from school_management_system_lite.users.models.user import User


async def get_by_user_id(
    db_session: AsyncSession, user_id: int
) -> UserEmailChange | None:
    stmt = select(UserEmailChange).where(UserEmailChange.user_id == user_id)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def get_by_email_change_token_hash(
    db_session: AsyncSession, email_change_token_hash: str
) -> User | None:
    query = (
        select(User)
        .join(
            UserEmailChange,
            UserEmailChange.user_id == User.id,
        )
        .where(UserEmailChange.email_change_token_hash == email_change_token_hash)
        .options(
            joinedload(User.email_change),
        )
    )

    result = await db_session.execute(query)

    return result.scalar_one_or_none()
