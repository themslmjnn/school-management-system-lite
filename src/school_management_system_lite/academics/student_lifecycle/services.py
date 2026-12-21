import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.academics.student_lifecycle.utils.exceptions import (
    UserAlreadyGraduatedError,
    UserAlreadyWithdrawnError,
)
from school_management_system_lite.users.repositories import user as user_repository
from school_management_system_lite.users.utils.constants import STUDENT_ROLE
from school_management_system_lite.users.utils.enums import UserStatus
from school_management_system_lite.users.utils.exceptions import UserNotFoundError

logger = structlog.get_logger(__name__)


async def graduate_student(
    db_session: AsyncSession,
    *,
    actor_id: int,
    user_id: int,
) -> None:
    user = await user_repository.get_by_id(
        db_session, user_id=user_id, allowed_roles=STUDENT_ROLE, lock_row=True
    )
    if user is None:
        raise UserNotFoundError()

    if user.status == UserStatus.GRADUATED:
        raise UserAlreadyGraduatedError()

    user.status = UserStatus.GRADUATED

    await db_session.commit()

    logger.info(
        "user_graduated",
        user_id=user_id,
        actor_id=actor_id,
    )


async def withdraw_student(
    db_session: AsyncSession,
    *,
    actor_id: int,
    user_id: int,
) -> None:
    user = await user_repository.get_by_id(
        db_session, user_id=user_id, allowed_roles=STUDENT_ROLE, lock_row=True
    )
    if user is None:
        raise UserNotFoundError()

    if user.status == UserStatus.WITHDRAWN:
        raise UserAlreadyWithdrawnError()

    user.status = UserStatus.WITHDRAWN

    await db_session.commit()

    logger.info(
        "user_withdrawn",
        user_id=user_id,
        actor_id=actor_id,
    )


async def expel_student(
    db_session: AsyncSession,
    *,
    actor_id: int,
    user_id: int,
) -> None:
    user = await user_repository.get_by_id(
        db_session, user_id=user_id, allowed_roles=STUDENT_ROLE, lock_row=True
    )
    if user is None:
        raise UserNotFoundError()

    if user.status == UserStatus.EXPELLED:
        raise UserAlreadyWithdrawnError()

    user.status = UserStatus.EXPELLED

    await db_session.commit()

    logger.info(
        "user_expelled",
        user_id=user_id,
        actor_id=actor_id,
    )
