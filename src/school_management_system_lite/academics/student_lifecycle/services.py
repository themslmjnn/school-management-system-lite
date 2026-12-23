import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.academics.student_lifecycle import (
    exceptions as academics_exceptions,
)
from school_management_system_lite.users.repositories import user as user_repository
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.constants import STUDENT_ROLE
from school_management_system_lite.users.utils.enums import UserStatus

logger = structlog.get_logger(__name__)


async def graduate_student(
    db_session: AsyncSession,
    *,
    actor_id: int,
    target_user_id: int,
) -> None:
    user = await user_repository.get_by_id(
        db_session,
        user_id=target_user_id,
        allowed_roles=STUDENT_ROLE,
        lock_row=True,
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status == UserStatus.GRADUATED:
        raise academics_exceptions.UserAlreadyGraduatedError()

    user.status = UserStatus.GRADUATED

    await db_session.commit()

    logger.info(
        "user_is_graduated",
        actor_id=actor_id,
        target_user_id=target_user_id,
    )


async def withdraw_student(
    db_session: AsyncSession,
    *,
    actor_id: int,
    target_user_id: int,
) -> None:
    user = await user_repository.get_by_id(
        db_session,
        user_id=target_user_id,
        allowed_roles=STUDENT_ROLE,
        lock_row=True,
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status == UserStatus.WITHDRAWN:
        raise academics_exceptions.UserAlreadyWithdrawnError()

    user.status = UserStatus.WITHDRAWN

    await db_session.commit()

    logger.info(
        "user_is_withdrawn",
        actor_id=actor_id,
        target_user_id=target_user_id,
    )


async def expel_student(
    db_session: AsyncSession,
    *,
    actor_id: int,
    target_user_id: int,
) -> None:
    user = await user_repository.get_by_id(
        db_session,
        user_id=target_user_id,
        allowed_roles=STUDENT_ROLE,
        lock_row=True,
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status == UserStatus.EXPELLED:
        raise academics_exceptions.UserAlreadyExpelledError()

    user.status = UserStatus.EXPELLED

    await db_session.commit()

    logger.info(
        "user_expelled",
        actor_id=actor_id,
        target_user_id=target_user_id,
    )
