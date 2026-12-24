from collections.abc import Callable
from typing import Any

import pytest
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.session import UserSession
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.schemas.public import LoginResponse
from school_management_system_lite.auth.services import public as auth_service
from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.auth.utils.constants import (
    PASSWORD_MAX_BYTES,
    USER_AGENT_MAX_LENGTH,
)
from school_management_system_lite.auth.utils.security import (
    hash_password,
    verify_password,
)
from school_management_system_lite.auth.utils.tokens import decode_access_token
from school_management_system_lite.core.config import get_settings
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.constants import EMAIL_MAX_LENGTH
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user

VALID_PASSWORD = "TestPassword_123!"
NEW_PASSWORD = "AnotherPassword_456!"
CLIENT_IP = "203.0.113.10"
CLIENT_USER_AGENT = "pytest-agent/1.0"


async def _login(
    test_db_session: AsyncSession,
    username: str,
    password: str = VALID_PASSWORD,
    *,
    ip_address: str | None = CLIENT_IP,
    user_agent: str | None = CLIENT_USER_AGENT,
) -> LoginResponse:
    form_data = OAuth2PasswordRequestForm(username=username, password=password)

    return await auth_service.login(
        test_db_session,
        form_data=form_data,
        ip_address=ip_address,
        user_agent=user_agent,
        settings=get_settings(),
    )


async def _get_user_session(test_db_session: AsyncSession, user: User) -> UserSession:
    user_session = await auth_session_repository.get_by_user_id(
        test_db_session, user.id
    )

    assert user_session is not None

    return user_session


def _decode_claims(login_response: LoginResponse) -> dict[str, Any]:
    return decode_access_token(login_response.access_token, get_settings())


async def _get_session_state(
    test_db_session: AsyncSession, user: User
) -> tuple[int, str | None, str | None]:
    user_session = await _get_user_session(test_db_session, user)

    return (
        user_session.access_token_version,
        user_session.ip_address,
        user_session.user_agent,
    )


def _change_user_after_password_check(
    monkeypatch: pytest.MonkeyPatch,
    test_db_session: AsyncSession,
    user: User,
    **changes: Any,
) -> None:
    async def verify_then_change(
        plain_password: str, hashed_password: str | None
    ) -> bool:
        is_password_matched = await verify_password(plain_password, hashed_password)

        for field_name, new_value in changes.items():
            setattr(user, field_name, new_value)

        await test_db_session.flush()

        return is_password_matched

    monkeypatch.setattr(auth_service, "verify_password", verify_then_change)


class TestSuccessFlow:
    async def test_login_valid_credentials_returns_bearer_token_with_expected_claims(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        login_response = await _login(test_db_session, teacher.email)

        user_session = await _get_user_session(test_db_session, teacher)
        claims = _decode_claims(login_response)

        assert login_response.token_type == "bearer"
        assert claims["sub"] == str(teacher.id)
        assert UserRole(claims["role"]) == teacher.role
        assert claims["session_id"] == user_session.id
        assert claims["atv"] == user_session.access_token_version
        assert claims["type"] == "access"

    @pytest.mark.parametrize(
        "status",
        [
            UserStatus.ACTIVE,
            UserStatus.GRADUATED,
            UserStatus.EXPELLED,
            UserStatus.WITHDRAWN,
        ],
        ids=["active", "graduated", "expelled", "withdrawn"],
    )
    async def test_login_allowed_status_returns_token(
        self, test_db_session: AsyncSession, status: UserStatus
    ) -> None:
        user = await make_user(test_db_session, role=UserRole.TEACHER, status=status)

        login_response = await _login(test_db_session, user.email)

        assert _decode_claims(login_response)["sub"] == str(user.id)

    @pytest.mark.parametrize(
        "role",
        [
            UserRole.SYSTEM_ADMIN,
            UserRole.DIRECTOR,
            UserRole.TEACHER,
            UserRole.STUDENT,
        ],
        ids=["system_admin", "director", "teacher", "student"],
    )
    async def test_login_every_role_returns_token_with_that_role(
        self, test_db_session: AsyncSession, role: UserRole
    ) -> None:
        user = await make_user(test_db_session, role=role)

        login_response = await _login(test_db_session, user.email)

        assert UserRole(_decode_claims(login_response)["role"]) == role

    async def test_login_password_at_byte_limit_returns_token(
        self, test_db_session: AsyncSession
    ) -> None:
        password_at_limit = "Aa1!" + "x" * (PASSWORD_MAX_BYTES - 4)
        user = await make_user(
            test_db_session, role=UserRole.TEACHER, password=password_at_limit
        )

        login_response = await _login(test_db_session, user.email, password_at_limit)

        assert _decode_claims(login_response)["sub"] == str(user.id)


class TestSessionInvalidation:
    async def test_login_existing_session_increments_version_and_stores_client_info(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        user_session = await _get_user_session(test_db_session, teacher)
        session_id = user_session.id
        initial_version = user_session.access_token_version

        await _login(test_db_session, teacher.email)

        reloaded_session = await _get_user_session(test_db_session, teacher)

        assert reloaded_session.id == session_id
        assert reloaded_session.access_token_version == initial_version + 1
        assert reloaded_session.ip_address == CLIENT_IP
        assert reloaded_session.user_agent == CLIENT_USER_AGENT

    async def test_login_without_session_creates_session_with_version_one(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        existing_session = await _get_user_session(test_db_session, teacher)

        await test_db_session.delete(existing_session)
        await test_db_session.flush()

        login_response = await _login(test_db_session, teacher.email)

        created_session = await _get_user_session(test_db_session, teacher)

        assert created_session.access_token_version == 1
        assert created_session.ip_address == CLIENT_IP
        assert created_session.user_agent == CLIENT_USER_AGENT
        assert _decode_claims(login_response)["atv"] == 1

    async def test_login_twice_increments_token_version_each_time(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        first_response = await _login(test_db_session, teacher.email)
        second_response = await _login(test_db_session, teacher.email)

        first_version = _decode_claims(first_response)["atv"]
        second_version = _decode_claims(second_response)["atv"]

        assert second_version == first_version + 1

    async def test_login_rejected_leaves_session_unchanged(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        user_session = await _get_user_session(test_db_session, teacher)
        user_session.ip_address = "198.51.100.1"
        user_session.user_agent = "original-agent"

        await test_db_session.flush()

        original_state = (
            user_session.access_token_version,
            user_session.ip_address,
            user_session.user_agent,
        )

        with pytest.raises(auth_exceptions.InvalidCredentialsError):
            await _login(
                test_db_session,
                teacher.email,
                "Wrong_Password_1!",
                ip_address=CLIENT_IP,
                user_agent=CLIENT_USER_AGENT,
            )

        reloaded_session = await _get_user_session(test_db_session, teacher)

        assert original_state == (
            reloaded_session.access_token_version,
            reloaded_session.ip_address,
            reloaded_session.user_agent,
        )


class TestInputNormalization:
    @pytest.mark.parametrize(
        "transform_email",
        [
            pytest.param(lambda email: email.upper(), id="uppercase"),
            pytest.param(lambda email: f"  {email}  ", id="surrounding_whitespace"),
            pytest.param(
                lambda email: f"  {email.title()}\t", id="mixed_case_with_whitespace"
            ),
        ],
    )
    async def test_login_email_with_different_form_matches_stored_email(
        self,
        test_db_session: AsyncSession,
        teacher: User,
        transform_email: Callable[[str], str],
    ) -> None:
        login_response = await _login(test_db_session, transform_email(teacher.email))

        assert _decode_claims(login_response)["sub"] == str(teacher.id)

    @pytest.mark.parametrize(
        ("raw_user_agent", "expected_user_agent"),
        [
            pytest.param(None, None, id="missing_header"),
            pytest.param("   ", None, id="blank"),
            pytest.param("  pytest-agent  ", "pytest-agent", id="padded"),
            pytest.param(
                "a" * (USER_AGENT_MAX_LENGTH + 100),
                "a" * USER_AGENT_MAX_LENGTH,
                id="too_long",
            ),
        ],
    )
    async def test_login_user_agent_is_normalized_before_storing(
        self,
        test_db_session: AsyncSession,
        teacher: User,
        raw_user_agent: str | None,
        expected_user_agent: str | None,
    ) -> None:
        await _login(test_db_session, teacher.email, user_agent=raw_user_agent)

        user_session = await _get_user_session(test_db_session, teacher)

        assert user_session.user_agent == expected_user_agent


class TestRejectedRequests:
    @pytest.mark.parametrize(
        ("username_override", "password"),
        [
            pytest.param(None, "Wrong_Password_1!", id="wrong_password"),
            pytest.param("nobody@example.com", VALID_PASSWORD, id="unknown_email"),
        ],
    )
    async def test_login_invalid_credentials_raises_invalid_credentials(
        self,
        test_db_session: AsyncSession,
        teacher: User,
        username_override: str | None,
        password: str,
    ) -> None:
        with pytest.raises(auth_exceptions.InvalidCredentialsError):
            await _login(test_db_session, username_override or teacher.email, password)

    @pytest.mark.parametrize(
        "user_kwargs",
        [
            pytest.param(
                {"status": UserStatus.ACTIVE, "password": None},
                id="active_without_password",
            ),
            pytest.param(
                {"status": UserStatus.PENDING_ACTIVATION},
                id="pending_activation_without_password",
            ),
            pytest.param({"status": UserStatus.INACTIVE}, id="inactive"),
        ],
    )
    async def test_login_unusable_account_raises_invalid_credentials(
        self, test_db_session: AsyncSession, user_kwargs: dict[str, Any]
    ) -> None:
        user = await make_user(test_db_session, role=UserRole.TEACHER, **user_kwargs)

        with pytest.raises(auth_exceptions.InvalidCredentialsError):
            await _login(test_db_session, user.email)

    async def test_login_pending_activation_user_with_password_raises_invalid_credentials(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.PENDING_ACTIVATION,
        )
        user.password_hash = await hash_password(VALID_PASSWORD)

        await test_db_session.flush()

        with pytest.raises(auth_exceptions.InvalidCredentialsError):
            await _login(test_db_session, user.email)

    async def test_login_password_longer_than_limit_with_matching_prefix_raises_invalid_credentials(
        self, test_db_session: AsyncSession
    ) -> None:
        password_at_limit = "Aa1!" + "x" * (PASSWORD_MAX_BYTES - 4)
        user = await make_user(
            test_db_session, role=UserRole.TEACHER, password=password_at_limit
        )

        with pytest.raises(auth_exceptions.InvalidCredentialsError):
            await _login(test_db_session, user.email, password_at_limit + "extra")

    @pytest.mark.parametrize(
        "malformed_username",
        [
            pytest.param("kelvin_user\x00@example.com", id="null_character"),
            pytest.param("kelvin_user.example.com", id="missing_at_sign"),
            pytest.param("a" * EMAIL_MAX_LENGTH + "@example.com", id="too_long"),
            pytest.param("   ", id="blank"),
            pytest.param("\u212aelvin_user@example.com", id="kelvin_sign"),
        ],
    )
    async def test_login_malformed_email_raises_invalid_credentials(
        self, test_db_session: AsyncSession, malformed_username: str
    ) -> None:
        await make_user(
            test_db_session, role=UserRole.TEACHER, email="kelvin_user@example.com"
        )

        with pytest.raises(auth_exceptions.InvalidCredentialsError):
            await _login(test_db_session, malformed_username)


class TestConcurrentChange:
    async def test_login_password_changed_during_verification_raises_invalid_credentials(
        self,
        test_db_session: AsyncSession,
        teacher: User,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        original_session_state = await _get_session_state(test_db_session, teacher)
        _change_user_after_password_check(
            monkeypatch,
            test_db_session,
            teacher,
            password_hash=await hash_password(NEW_PASSWORD),
        )

        with pytest.raises(auth_exceptions.InvalidCredentialsError):
            await _login(test_db_session, teacher.email)

        assert (
            await _get_session_state(test_db_session, teacher) == original_session_state
        )

    async def test_login_account_deactivated_during_verification_raises_invalid_credentials(
        self,
        test_db_session: AsyncSession,
        teacher: User,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        original_session_state = await _get_session_state(test_db_session, teacher)
        _change_user_after_password_check(
            monkeypatch, test_db_session, teacher, status=UserStatus.INACTIVE
        )

        with pytest.raises(auth_exceptions.InvalidCredentialsError):
            await _login(test_db_session, teacher.email)

        assert (
            await _get_session_state(test_db_session, teacher) == original_session_state
        )
