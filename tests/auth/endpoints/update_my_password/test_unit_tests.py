from unittest.mock import AsyncMock

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.schemas import shared as auth_schemas_shared
from school_management_system_lite.auth.services import shared as auth_service_shared
from school_management_system_lite.auth.utils.exceptions import (
    IncorrectCurrentPasswordError,
    InvalidPasswordError,
    SamePasswordError,
)
from school_management_system_lite.auth.utils.security import (
    hash_password,
    verify_password,
)
from school_management_system_lite.core.exceptions.handlers import AppException
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.exceptions import UserNotFoundError
from tests.factories import make_password_reset, make_user

pytestmark = pytest.mark.usefixtures("mock_send_password_changed_notification")

CURRENT_PASSWORD = "TestPassword_123!"
NEW_PASSWORD = "NewPassword_456!"
CONCURRENT_PASSWORD = "ConcurrentPassword_789!"
UNKNOWN_USER_ID = 999_999

REJECTED_PASSWORD_CASES = [
    pytest.param(
        "WrongPassword_123!",
        NEW_PASSWORD,
        IncorrectCurrentPasswordError,
        id="wrong_current_password",
    ),
    pytest.param(
        CURRENT_PASSWORD,
        CURRENT_PASSWORD,
        SamePasswordError,
        id="same_password",
    ),
]


def _make_payload() -> auth_schemas_shared.UpdateMyPassword:
    return auth_schemas_shared.UpdateMyPassword(
        current_password=CURRENT_PASSWORD, new_password=NEW_PASSWORD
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


class TestSuccessFlow:
    async def test_update_my_password_valid_request_replaces_password(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        await test_db_session.commit()

        await auth_service_shared.update_my_password(
            test_db_session, user.id, _make_payload()
        )

        await test_db_session.rollback()
        await test_db_session.refresh(user)

        assert await verify_password(NEW_PASSWORD, user.password_hash)
        assert not await verify_password(CURRENT_PASSWORD, user.password_hash)

    async def test_update_my_password_valid_request_increments_token_version(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        await test_db_session.commit()
        _, version_before, _ = await _read_account_state(test_db_session, user)

        await auth_service_shared.update_my_password(
            test_db_session, user.id, _make_payload()
        )

        await test_db_session.rollback()
        _, version_after, _ = await _read_account_state(test_db_session, user)

        assert version_after == version_before + 1

    async def test_update_my_password_pending_reset_deletes_reset_row(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        await make_password_reset(test_db_session, user)
        await test_db_session.commit()

        await auth_service_shared.update_my_password(
            test_db_session, user.id, _make_payload()
        )

        await test_db_session.rollback()
        _, _, has_reset_row = await _read_account_state(test_db_session, user)

        assert not has_reset_row

    async def test_update_my_password_valid_request_leaves_other_users_unchanged(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        other_user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        await make_password_reset(test_db_session, other_user)
        await test_db_session.commit()
        other_state_before = await _read_account_state(test_db_session, other_user)

        await auth_service_shared.update_my_password(
            test_db_session, user.id, _make_payload()
        )

        other_state_after = await _read_account_state(test_db_session, other_user)

        assert other_state_after == other_state_before


class TestNotificationEmail:
    async def test_update_my_password_valid_request_sends_one_notification(
        self,
        test_db_session: AsyncSession,
        mock_send_password_changed_notification: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        await test_db_session.commit()

        await auth_service_shared.update_my_password(
            test_db_session, user.id, _make_payload()
        )

        mock_send_password_changed_notification.assert_called_once_with(
            to_email=user.email
        )


class TestFailureHandling:
    async def test_update_my_password_unknown_user_raises_user_not_found_error(
        self,
        test_db_session: AsyncSession,
        mock_send_password_changed_notification: AsyncMock,
    ) -> None:
        with pytest.raises(UserNotFoundError):
            await auth_service_shared.update_my_password(
                test_db_session, UNKNOWN_USER_ID, _make_payload()
            )

        mock_send_password_changed_notification.assert_not_called()

    async def test_update_my_password_user_without_password_raises_invalid_password_error(
        self,
        test_db_session: AsyncSession,
        mock_send_password_changed_notification: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, password=None)
        await test_db_session.commit()

        with pytest.raises(InvalidPasswordError):
            await auth_service_shared.update_my_password(
                test_db_session, user.id, _make_payload()
            )

        mock_send_password_changed_notification.assert_not_called()

    @pytest.mark.parametrize(
        ("current_password", "new_password", "expected_error"),
        REJECTED_PASSWORD_CASES,
    )
    async def test_update_my_password_rejected_password_changes_nothing(
        self,
        test_db_session: AsyncSession,
        mock_send_password_changed_notification: AsyncMock,
        current_password: str,
        new_password: str,
        expected_error: type[AppException],
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        await make_password_reset(test_db_session, user)
        await test_db_session.commit()
        state_before = await _read_account_state(test_db_session, user)
        payload = auth_schemas_shared.UpdateMyPassword.model_construct(
            current_password=current_password, new_password=new_password
        )

        with pytest.raises(expected_error):
            await auth_service_shared.update_my_password(
                test_db_session, user.id, payload
            )

        await test_db_session.rollback()

        assert await _read_account_state(test_db_session, user) == state_before
        mock_send_password_changed_notification.assert_not_called()

    async def test_update_my_password_concurrent_password_change_raises_incorrect_password_error(
        self,
        test_db_session: AsyncSession,
        monkeypatch: pytest.MonkeyPatch,
        mock_send_password_changed_notification: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, password=CURRENT_PASSWORD)
        await make_password_reset(test_db_session, user)
        await test_db_session.commit()
        state_before = await _read_account_state(test_db_session, user)
        user_id = user.id
        concurrent_password_hash = await hash_password(CONCURRENT_PASSWORD)

        async def _change_password_then_hash(password: str) -> str:
            await test_db_session.execute(
                update(User)
                .where(User.id == user_id)
                .values(password_hash=concurrent_password_hash)
                .execution_options(synchronize_session=False)
            )

            return await hash_password(password)

        monkeypatch.setattr(
            auth_service_shared, "hash_password", _change_password_then_hash
        )

        with pytest.raises(IncorrectCurrentPasswordError):
            await auth_service_shared.update_my_password(
                test_db_session, user_id, _make_payload()
            )

        await test_db_session.rollback()

        assert await _read_account_state(test_db_session, user) == state_before
        mock_send_password_changed_notification.assert_not_called()
