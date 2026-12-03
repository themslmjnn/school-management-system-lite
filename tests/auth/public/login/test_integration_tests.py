from collections.abc import Callable
from typing import Any

import pytest
from httpx import AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.auth.utils.constants import USER_AGENT_MAX_LENGTH
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user

LOGIN_URL = "/auth/login"
PROTECTED_URL = "/users/me"
VALID_PASSWORD = "TestPassword_123!"  # same default as make_user
TEST_CLIENT_IP = "127.0.0.1"  # httpx ASGITransport default client address


def _bearer_header(login_response: Response) -> dict[str, str]:
    return {"Authorization": f"Bearer {login_response.json()['access_token']}"}


class TestLoginEndpointSuccess:
    async def test_login_valid_credentials_returns_bearer_token(
        self, integration_client: AsyncClient, teacher: User
    ) -> None:
        response = await integration_client.post(
            LOGIN_URL, data={"username": teacher.email, "password": VALID_PASSWORD}
        )

        body = response.json()

        assert response.status_code == 200
        assert body["token_type"] == "bearer"
        assert body["access_token"]

    async def test_login_returned_token_authenticates_protected_endpoint(
        self, integration_client: AsyncClient, teacher: User
    ) -> None:
        login_response = await integration_client.post(
            LOGIN_URL, data={"username": teacher.email, "password": VALID_PASSWORD}
        )

        protected_response = await integration_client.get(
            PROTECTED_URL, headers=_bearer_header(login_response)
        )

        assert protected_response.status_code == 200

    async def test_login_valid_credentials_does_not_set_cookie(
        self, integration_client: AsyncClient, teacher: User
    ) -> None:
        response = await integration_client.post(
            LOGIN_URL, data={"username": teacher.email, "password": VALID_PASSWORD}
        )

        assert "set-cookie" not in response.headers

    @pytest.mark.parametrize(
        "transform_email",
        [
            pytest.param(lambda email: email.upper(), id="uppercase"),
            pytest.param(lambda email: f"  {email}  ", id="surrounding_whitespace"),
        ],
    )
    async def test_login_email_with_different_form_returns_token(
        self,
        integration_client: AsyncClient,
        teacher: User,
        transform_email: Callable[[str], str],
    ) -> None:
        response = await integration_client.post(
            LOGIN_URL,
            data={
                "username": transform_email(teacher.email),
                "password": VALID_PASSWORD,
            },
        )

        assert response.status_code == 200


class TestLoginEndpointSession:
    async def test_login_second_login_rejects_first_token(
        self, integration_client: AsyncClient, teacher: User
    ) -> None:
        credentials = {"username": teacher.email, "password": VALID_PASSWORD}

        first_login = await integration_client.post(LOGIN_URL, data=credentials)
        second_login = await integration_client.post(LOGIN_URL, data=credentials)

        first_token_response = await integration_client.get(
            PROTECTED_URL, headers=_bearer_header(first_login)
        )
        second_token_response = await integration_client.get(
            PROTECTED_URL, headers=_bearer_header(second_login)
        )

        assert first_token_response.status_code == 401
        assert (
            first_token_response.json()["error_code"]
            == auth_exceptions.InvalidAccessTokenError.error_code
        )
        assert second_token_response.status_code == 200

    async def test_login_stores_client_ip_and_user_agent(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        teacher: User,
    ) -> None:
        await integration_client.post(
            LOGIN_URL,
            data={"username": teacher.email, "password": VALID_PASSWORD},
            headers={"User-Agent": "pytest-agent/1.0"},
        )

        user_session = await auth_session_repository.get_by_user_id(
            test_db_session, teacher.id
        )

        assert user_session is not None
        assert user_session.ip_address == TEST_CLIENT_IP
        assert user_session.user_agent == "pytest-agent/1.0"

    async def test_login_oversized_user_agent_succeeds_and_is_truncated(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        teacher: User,
    ) -> None:
        response = await integration_client.post(
            LOGIN_URL,
            data={"username": teacher.email, "password": VALID_PASSWORD},
            headers={"User-Agent": "a" * 1000},
        )

        user_session = await auth_session_repository.get_by_user_id(
            test_db_session, teacher.id
        )

        assert response.status_code == 200
        assert user_session is not None
        assert user_session.user_agent == "a" * USER_AGENT_MAX_LENGTH


class TestLoginEndpointRejected:
    @pytest.mark.parametrize(
        ("user_kwargs", "username_override", "password"),
        [
            pytest.param({}, None, "Wrong_Password_1!", id="wrong_password"),
            pytest.param({}, "nobody@example.com", VALID_PASSWORD, id="unknown_email"),
            pytest.param(
                {"status": UserStatus.INACTIVE}, None, VALID_PASSWORD, id="inactive"
            ),
            pytest.param(
                {"status": UserStatus.PENDING_ACTIVATION},
                None,
                VALID_PASSWORD,
                id="pending_activation",
            ),
        ],
    )
    async def test_login_rejected_returns_identical_invalid_credentials_response(
        self,
        integration_client: AsyncClient,
        test_db_session: AsyncSession,
        user_kwargs: dict[str, Any],
        username_override: str | None,
        password: str,
    ) -> None:
        user = await make_user(test_db_session, role=UserRole.TEACHER, **user_kwargs)

        response = await integration_client.post(
            LOGIN_URL,
            data={"username": username_override or user.email, "password": password},
        )

        assert response.status_code == 401
        assert response.json() == {
            "error_code": auth_exceptions.InvalidCredentialsError.error_code,
            "detail": auth_exceptions.InvalidCredentialsError.detail,
        }


class TestLoginEndpointRequestValidation:
    @pytest.mark.parametrize(
        "request_kwargs",
        [
            pytest.param({"data": {"password": VALID_PASSWORD}}, id="missing_username"),
            pytest.param(
                {"data": {"username": "someone@example.com"}}, id="missing_password"
            ),
            pytest.param(
                {
                    "json": {
                        "username": "someone@example.com",
                        "password": VALID_PASSWORD,
                    }
                },
                id="json_body_instead_of_form",
            ),
        ],
    )
    async def test_login_invalid_request_returns_validation_error(
        self, integration_client: AsyncClient, request_kwargs: dict[str, Any]
    ) -> None:
        response = await integration_client.post(LOGIN_URL, **request_kwargs)

        assert response.status_code == 422
        assert response.json()["error_code"] == "VALIDATION_ERROR"
