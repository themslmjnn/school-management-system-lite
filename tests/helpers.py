from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.utils.tokens import create_access_token
from school_management_system_lite.core.config import get_settings
from school_management_system_lite.users.models.user import User

settings = get_settings()


async def make_auth_header(test_db_session: AsyncSession, user: User) -> dict[str, str]:
    user_session = await auth_session_repository.get_by_user_id(
        test_db_session, user.id
    )

    access_token = create_access_token(
        user_id=user.id,
        role=user.role,
        session_id=user_session.id,
        access_token_version=user_session.access_token_version,
        settings=get_settings(),
    )

    return {"Authorization": f"Bearer {access_token}"}


import asyncio
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select

from school_management_system_lite.auth.models.session import UserSession
from school_management_system_lite.core.email import service as email_service
from school_management_system_lite.users.models.email_change import UserEmailChange


@dataclass(frozen=True)
class EmailChangeState:
    email: str
    pending_new_email: str | None
    pending_token_hash: str | None
    access_token_version: int
    refresh_token_hash: str | None
    refresh_token_expires_at: datetime | None


async def read_email_change_state(
    test_db_session: AsyncSession, user_id: int
) -> EmailChangeState:
    """Read the stored values, bypassing objects cached in the session."""

    stmt = (
        select(
            User.email,
            UserEmailChange.new_email,
            UserEmailChange.email_change_token_hash,
            UserSession.access_token_version,
            UserSession.refresh_token_hash,
            UserSession.refresh_token_expires_at,
        )
        .join(UserSession, UserSession.user_id == User.id)
        .outerjoin(UserEmailChange, UserEmailChange.user_id == User.id)
        .where(User.id == user_id)
    )

    row = (await test_db_session.execute(stmt)).one()

    return EmailChangeState(*row)


async def wait_for_background_emails() -> None:
    await asyncio.gather(*email_service._background_tasks)
