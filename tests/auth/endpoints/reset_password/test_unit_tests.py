from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.session import UserSession
from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.schemas.public import ResetPassword
from school_management_system_lite.auth.services import public as auth_service_public
from school_management_system_lite.auth.utils.exceptions import (
    ExpiredPasswordResetTokenError,
    InvalidPasswordResetTokenError,
    SamePasswordError,
)
from school_management_system_lite.auth.utils.security import verify_password
from school_management_system_lite.core.security import generate_token
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserStatus
from tests.factories import make_password_reset, make_user

CURRENT_PASSWORD = "TestPassword_123!"
NEW_PASSWORD = "NewPassword_456!"

RESETTABLE_STATUSES = (
    UserStatus.ACTIVE,
    UserStatus.INACTIVE,
    UserStatus.GRADUATED,
    UserStatus.EXPELLED,
    UserStatus.WITHDRAWN,
)


async def _make_reset_token(
    test_db_session: AsyncSession, user: User, *, expires_at: datetime | None = None
) -> str:
    password_reset = await make_password_reset(test_db_session, user)
    raw_token, token_hash = generate_token()

    password_reset.password_reset_token_hash = token_hash

    if expires_at is not None:
        password_reset.password_reset_token_expires_at = expires_at

    await test_db_session.commit()

    return raw_token


def _make_payload(token: str, *, password: str = NEW_PASSWORD) -> ResetPassword:
    return ResetPassword(
        reset_password_token=token,
        new_password=password,
        confirm_password=password,
    )


async def _read_account_state(
    test_db_session: AsyncSession, user: User
) -> tuple[str | None, int, bool]:
    await test_db_session.refresh(user)

    user_session = await auth_session_repository.get_by_user_id(
        test_db_session, user.id
    )
    assert user_session is not None
    await test_db_session.refresh(user_session)

    password_reset = await auth_password_reset_repository.get_by_user_id(
        test_db_session, user.id
    )

    return (
        user.password_hash,
        user_session.access_token_version,
        password_reset is not None,
    )


@pytest.fixture(autouse=True)
def notification_mock(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    mock = AsyncMock()

    monkeypatch.setattr(auth_service_public, "send_password_changed_notification", mock)

    return mock


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "user_status",
        RESETTABLE_STATUSES,
        ids=[user_status.name.lower() for user_status in RESETTABLE_STATUSES],
    )
    async def test_reset_password_valid_token_updates_password_hash(
        self, test_db_session: AsyncSession, user_status: UserStatus
    ) -> None:
        user = await make_user(test_db_session, status=user_status)
        token = await _make_reset_token(test_db_session, user)

        await auth_service_public.reset_password(test_db_session, _make_payload(token))

        await test_db_session.refresh(user)

        assert await verify_password(NEW_PASSWORD, user.password_hash)
        assert not await verify_password(CURRENT_PASSWORD, user.password_hash)
        assert user.status == user_status

    async def test_reset_password_valid_token_deletes_reset_row_and_increments_token_version(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(test_db_session, user)

        _, version_before, _ = await _read_account_state(test_db_session, user)

        await auth_service_public.reset_password(test_db_session, _make_payload(token))

        _, version_after, has_reset_row = await _read_account_state(
            test_db_session, user
        )

        assert version_after == version_before + 1
        assert not has_reset_row

    async def test_reset_password_user_without_session_updates_password(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        await test_db_session.execute(
            delete(UserSession).where(UserSession.user_id == user.id)
        )
        token = await _make_reset_token(test_db_session, user)

        await auth_service_public.reset_password(test_db_session, _make_payload(token))

        await test_db_session.refresh(user)

        assert await verify_password(NEW_PASSWORD, user.password_hash)
        assert (
            await auth_session_repository.get_by_user_id(test_db_session, user.id)
            is None
        )


class TestNotificationEmail:
    async def test_reset_password_valid_token_sends_password_changed_notification(
        self, test_db_session: AsyncSession, notification_mock: AsyncMock
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(test_db_session, user)

        await auth_service_public.reset_password(test_db_session, _make_payload(token))

        notification_mock.assert_called_once_with(user.email)


class TestFailureHandling:
    async def test_reset_password_unknown_token_raises_invalid_token_error(
        self, test_db_session: AsyncSession, notification_mock: AsyncMock
    ) -> None:
        unknown_token, _ = generate_token()

        with pytest.raises(InvalidPasswordResetTokenError):
            await auth_service_public.reset_password(
                test_db_session, _make_payload(unknown_token)
            )

        notification_mock.assert_not_called()

    async def test_reset_password_used_token_raises_invalid_token_error(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(test_db_session, user)
        await auth_service_public.reset_password(test_db_session, _make_payload(token))

        with pytest.raises(InvalidPasswordResetTokenError):
            await auth_service_public.reset_password(
                test_db_session,
                _make_payload(token, password="AnotherPassword_789!"),
            )

    async def test_reset_password_expired_token_raises_expired_token_error(
        self, test_db_session: AsyncSession, notification_mock: AsyncMock
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(
            test_db_session, user, expires_at=datetime.now(UTC) - timedelta(minutes=1)
        )
        state_before = await _read_account_state(test_db_session, user)

        with pytest.raises(ExpiredPasswordResetTokenError):
            await auth_service_public.reset_password(
                test_db_session, _make_payload(token)
            )

        await test_db_session.rollback()

        assert await _read_account_state(test_db_session, user) == state_before
        notification_mock.assert_not_called()

    async def test_reset_password_pending_activation_user_raises_invalid_token_error(
        self, test_db_session: AsyncSession, notification_mock: AsyncMock
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        token = await _make_reset_token(test_db_session, user)
        state_before = await _read_account_state(test_db_session, user)

        with pytest.raises(InvalidPasswordResetTokenError):
            await auth_service_public.reset_password(
                test_db_session, _make_payload(token)
            )

        await test_db_session.rollback()

        assert await _read_account_state(test_db_session, user) == state_before
        notification_mock.assert_not_called()

    async def test_reset_password_same_as_current_password_raises_same_password_error(
        self, test_db_session: AsyncSession, notification_mock: AsyncMock
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        token = await _make_reset_token(test_db_session, user)
        state_before = await _read_account_state(test_db_session, user)

        with pytest.raises(SamePasswordError):
            await auth_service_public.reset_password(
                test_db_session, _make_payload(token, password=CURRENT_PASSWORD)
            )

        await test_db_session.rollback()

        assert await _read_account_state(test_db_session, user) == state_before
        notification_mock.assert_not_called()

    async def test_reset_password_token_removed_before_lock_raises_invalid_token_error(
        self,
        test_db_session: AsyncSession,
        monkeypatch: pytest.MonkeyPatch,
        notification_mock: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session)
        token = await _make_reset_token(test_db_session, user)
        state_before = await _read_account_state(test_db_session, user)
        user_id = user.id
        original_refresh = test_db_session.refresh

        async def _delete_token_then_refresh(*args: Any, **kwargs: Any) -> None:
            await auth_password_reset_repository.delete_by_user_id(
                test_db_session, user_id
            )
            await original_refresh(*args, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(test_db_session, "refresh", _delete_token_then_refresh)

            with pytest.raises(InvalidPasswordResetTokenError):
                await auth_service_public.reset_password(
                    test_db_session, _make_payload(token)
                )

        await test_db_session.rollback()

        assert await _read_account_state(test_db_session, user) == state_before
        notification_mock.assert_not_called()
