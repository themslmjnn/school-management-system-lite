from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.session import UserSession
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.services import shared as auth_service_shared
from school_management_system_lite.core.dependencies.auth import CurrentUser
from school_management_system_lite.users.models.user import User


async def _get_user_session(test_db_session: AsyncSession, user_id: int) -> UserSession:
    user_session = await auth_session_repository.get_by_user_id(
        test_db_session, user_id
    )
    assert user_session is not None

    await test_db_session.refresh(user_session)

    return user_session


class TestSuccessFlow:
    async def test_logout_active_session_commits_incremented_token_version(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        user_id = teacher.id
        session_before = await _get_user_session(test_db_session, user_id)
        session_id = session_before.id
        version_before = session_before.access_token_version
        current_user = CurrentUser(
            user_id=user_id, role=teacher.role, session_id=session_id
        )
        await test_db_session.commit()

        await auth_service_shared.logout(test_db_session, current_user)
        await test_db_session.rollback()

        session_after = await _get_user_session(test_db_session, user_id)

        assert session_after.id == session_id
        assert session_after.access_token_version == version_before + 1

    async def test_logout_active_session_leaves_other_sessions_unchanged(
        self, test_db_session: AsyncSession, teacher: User, student: User
    ) -> None:
        other_user_id = student.id
        other_session_before = await _get_user_session(test_db_session, other_user_id)
        other_version_before = other_session_before.access_token_version
        session = await _get_user_session(test_db_session, teacher.id)
        current_user = CurrentUser(
            user_id=teacher.id, role=teacher.role, session_id=session.id
        )

        await auth_service_shared.logout(test_db_session, current_user)

        other_session_after = await _get_user_session(test_db_session, other_user_id)

        assert other_session_after.access_token_version == other_version_before
