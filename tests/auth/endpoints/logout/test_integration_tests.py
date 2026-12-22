from typing import NoReturn

import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.session import UserSession
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.utils.exceptions import (
    InvalidAccessTokenError,
)
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole
from tests.factories import make_user
from tests.helpers import make_auth_header

LOGOUT_URL = "/auth/logout"

INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"

ALL_ROLES = (
    UserRole.SYSTEM_ADMIN,
    UserRole.DIRECTOR,
    UserRole.TEACHER,
    UserRole.STUDENT,
)


async def _get_user_session(test_db_session: AsyncSession, user_id: int) -> UserSession:
    user_session = await auth_session_repository.get_by_user_id(
        test_db_session, user_id
    )
    assert user_session is not None

    await test_db_session.refresh(user_session)

    return user_session


async def _fail_commit(*args: object, **kwargs: object) -> NoReturn:
    raise SQLAlchemyError("commit failed")


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "role", ALL_ROLES, ids=[role.name.lower() for role in ALL_ROLES]
    )
    async def test_logout_valid_token_returns_204_with_empty_body(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role)
        headers = await make_auth_header(test_db_session, user)

        response = await integration_client.post(LOGOUT_URL, headers=headers)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert response.content == b""


class TestSessionRow:
    async def test_logout_valid_token_increments_access_token_version(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        teacher: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, teacher)
        session_before = await _get_user_session(test_db_session, teacher.id)
        version_before = session_before.access_token_version

        response = await integration_client.post(LOGOUT_URL, headers=headers)

        session_after = await _get_user_session(test_db_session, teacher.id)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert session_after.access_token_version == version_before + 1

    async def test_logout_token_reused_after_logout_returns_401(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        teacher: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, teacher)
        session_before = await _get_user_session(test_db_session, teacher.id)
        version_before = session_before.access_token_version
        first_response = await integration_client.post(LOGOUT_URL, headers=headers)
        assert first_response.status_code == status.HTTP_204_NO_CONTENT

        second_response = await integration_client.post(LOGOUT_URL, headers=headers)

        session_after = await _get_user_session(test_db_session, teacher.id)

        assert second_response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            second_response.json()["error_code"] == InvalidAccessTokenError.error_code
        )
        assert session_after.access_token_version == version_before + 1


class TestAuth:
    async def test_logout_without_token_returns_401_and_keeps_token_version(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        teacher: User,
    ) -> None:
        session_before = await _get_user_session(test_db_session, teacher.id)
        version_before = session_before.access_token_version

        response = await integration_client.post(LOGOUT_URL)

        session_after = await _get_user_session(test_db_session, teacher.id)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == InvalidAccessTokenError.error_code
        assert session_after.access_token_version == version_before

    async def test_logout_malformed_token_returns_401_and_keeps_token_version(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        teacher: User,
    ) -> None:
        headers = {"Authorization": "Bearer not-a-valid-token"}
        session_before = await _get_user_session(test_db_session, teacher.id)
        version_before = session_before.access_token_version

        response = await integration_client.post(LOGOUT_URL, headers=headers)

        session_after = await _get_user_session(test_db_session, teacher.id)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == InvalidAccessTokenError.error_code
        assert session_after.access_token_version == version_before


class TestFailureHandling:
    async def test_logout_commit_failure_returns_500_and_keeps_token_version(
        self,
        test_db_session: AsyncSession,
        server_error_client: AsyncClient,
        teacher: User,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        headers = await make_auth_header(test_db_session, teacher)
        session_before = await _get_user_session(test_db_session, teacher.id)
        version_before = session_before.access_token_version
        await test_db_session.commit()
        monkeypatch.setattr(AsyncSession, "commit", _fail_commit)

        response = await server_error_client.post(LOGOUT_URL, headers=headers)

        session_after = await _get_user_session(test_db_session, teacher.id)

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json()["error_code"] == INTERNAL_SERVER_ERROR_CODE
        assert session_after.access_token_version == version_before
