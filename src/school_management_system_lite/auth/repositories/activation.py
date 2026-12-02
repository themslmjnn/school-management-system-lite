from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from school_management_system_lite.auth.models.activation import UserActivation
from school_management_system_lite.users.models.user import User


async def get_by_user_id(
    db_session: AsyncSession, user_id: int
) -> UserActivation | None:
    stmt = select(UserActivation).where(UserActivation.user_id == user_id)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def get_by_activation_token_hash(
    db_session: AsyncSession, activation_token_hash: str
) -> User | None:
    query = (
        select(User)
        .join(
            UserActivation,
            UserActivation.user_id == User.id,
        )
        .where(UserActivation.activation_token_hash == activation_token_hash)
        .options(
            joinedload(User.activation),
        )
    )

    result = await db_session.execute(query)

    return result.scalar_one_or_none()


async def claim_activation_token(db_session: AsyncSession, user_id: int) -> bool:
    """
    Atomically delete the UserActivation row using DELETE ... RETURNING.
    Returns True if the row was claimed, False if another request got there first.
    """

    query = (
        delete(UserActivation)
        .where(UserActivation.user_id == user_id)
        .returning(UserActivation.id)
    )

    result = await db_session.execute(query)

    await db_session.flush()

    return result.scalar_one_or_none() is not None
