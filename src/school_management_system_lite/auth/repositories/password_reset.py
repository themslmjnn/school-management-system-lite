from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from school_management_system_lite.auth.models.password_reset import UserPasswordReset
from school_management_system_lite.users.models.user import User


async def get_by_user_id(
    db_session: AsyncSession, user_id: int
) -> UserPasswordReset | None:
    stmt = select(UserPasswordReset).where(UserPasswordReset.user_id == user_id)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def get_by_password_reset_token_hash(
    db_session: AsyncSession,
    password_reset_token_hash: str,
    *,
    lock_row=True,
) -> User | None:
    stmt = (
        select(User)
        .join(
            UserPasswordReset,
            UserPasswordReset.user_id == User.id,
        )
        .where(UserPasswordReset.password_reset_token_hash == password_reset_token_hash)
        .options(
            contains_eager(User.password_reset),
        )
    )

    if lock_row:
        stmt = stmt.with_for_update(of=UserPasswordReset)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def insert_or_upsert_password_reset_row(
    db_session: AsyncSession,
    user_id: int,
    password_reset_token_hash: str,
    password_reset_token_expires_at: datetime,
) -> None:
    stmt = insert(UserPasswordReset).values(
        user_id=user_id,
        password_reset_token_hash=password_reset_token_hash,
        password_reset_token_expires_at=password_reset_token_expires_at,
    )

    stmt = stmt.on_conflict_do_update(
        index_elements=[UserPasswordReset.user_id],
        set_={
            "password_reset_token_hash": password_reset_token_hash,
            "password_reset_token_expires_at": password_reset_token_expires_at,
            "updated_at": datetime.now(UTC),
        },
    )

    await db_session.execute(stmt)


async def delete_by_user_id(db_session: AsyncSession, user_id: int) -> None:
    stmt = delete(UserPasswordReset).where(UserPasswordReset.user_id == user_id)

    await db_session.execute(stmt)
