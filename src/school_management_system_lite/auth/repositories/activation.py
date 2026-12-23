from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from school_management_system_lite.auth.models.activation import UserActivation
from school_management_system_lite.users.models.user import User


async def get_by_user_id(
    db_session: AsyncSession, user_id: int
) -> UserActivation | None:
    stmt = select(UserActivation).where(UserActivation.user_id == user_id)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def get_by_activation_token_hash(
    db_session: AsyncSession, activation_token_hash: str, *, lock_row: bool = False
) -> User | None:
    stmt = (
        select(User)
        .join(
            UserActivation,
            UserActivation.user_id == User.id,
        )
        .where(UserActivation.activation_token_hash == activation_token_hash)
        .options(
            contains_eager(User.activation),
        )
    )

    if lock_row:
        stmt = stmt.with_for_update(of=(User, UserActivation))

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def insert_or_upsert_activation_row(
    db_session: AsyncSession,
    user_id: int,
    activation_token_hash: str,
    activation_token_expires_at: datetime,
) -> None:
    stmt = insert(UserActivation).values(
        user_id=user_id,
        activation_token_hash=activation_token_hash,
        activation_token_expires_at=activation_token_expires_at,
    )

    stmt = stmt.on_conflict_do_update(
        index_elements=[UserActivation.user_id],
        set_={
            "activation_token_hash": activation_token_hash,
            "activation_token_expires_at": activation_token_expires_at,
            "updated_at": datetime.now(UTC),
        },
    )

    await db_session.execute(stmt)


async def delete_by_user_id(db_session: AsyncSession, user_id: int) -> None:
    stmt = delete(UserActivation).where(UserActivation.user_id == user_id)

    await db_session.execute(stmt)
