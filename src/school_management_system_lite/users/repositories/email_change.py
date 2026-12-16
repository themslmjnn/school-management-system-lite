from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from school_management_system_lite.users.models.email_change import UserEmailChange
from school_management_system_lite.users.models.user import User


async def insert_or_upsert_email_change_row(
    db_session: AsyncSession,
    user_id: int,
    new_email: str,
    email_change_token_hash: str,
    email_change_token_expires_at,
) -> None:
    stmt = insert(UserEmailChange).values(
        user_id=user_id,
        new_email=new_email,
        email_change_token_hash=email_change_token_hash,
        email_change_token_expires_at=email_change_token_expires_at,
    )

    stmt = stmt.on_conflict_do_update(
        index_elements=[UserEmailChange.user_id],
        set_={
            "new_email": new_email,
            "email_change_token_hash": email_change_token_hash,
            "email_change_token_expires_at": email_change_token_expires_at,
            "updated_at": datetime.now(UTC),
        },
    )

    await db_session.execute(stmt)


async def get_by_user_id(
    db_session: AsyncSession, user_id: int
) -> UserEmailChange | None:
    stmt = select(UserEmailChange).where(UserEmailChange.user_id == user_id)

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def get_by_email_change_token_hash(
    db_session: AsyncSession,
    email_change_token_hash: str,
    *,
    lock_row: bool = False,
) -> User | None:
    stmt = (
        select(User)
        .join(
            UserEmailChange,
            UserEmailChange.user_id == User.id,
        )
        .where(UserEmailChange.email_change_token_hash == email_change_token_hash)
        .options(
            contains_eager(User.email_change),
        )
    )

    if lock_row:
        stmt = stmt.with_for_update()

    result = await db_session.execute(stmt)

    return result.scalar_one_or_none()


async def delete_by_user_id(db_session: AsyncSession, user_id: int) -> None:
    stmt = delete(UserEmailChange).where(UserEmailChange.user_id == user_id)

    await db_session.execute(stmt)
