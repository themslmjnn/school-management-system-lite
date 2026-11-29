import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.enums import EmailStatus, EmailType
from school_management_system_lite.users.repositories import (
    email_change as user_email_change_repository,
)
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user
from tests.helpers import make_auth_header

URL = "/users/me/email"
CURRENT_EMAIL = "current_email@gmail.com"
NEW_EMAIL = "new_email@gmail.com"
TAKEN_EMAIL = "taken_email@gmail.com"


async def _create_user_with_header(
    test_db_session: AsyncSession,
    *,
    role: UserRole = UserRole.STUDENT,
    user_status: UserStatus = UserStatus.ACTIVE,
    email: str | None = None,
) -> tuple[int, dict[str, str]]:
    user = await make_user(test_db_session, role=role, status=user_status, email=email)
    headers = await make_auth_header(test_db_session, user)
    user_id = user.id

    await test_db_session.commit()

    return user_id, headers


async def _count_queued_emails(
    test_db_session: AsyncSession, recipient_email: str
) -> int:
    queued_emails = await email_repository.get_by_recipient_email(
        test_db_session,
        recipient_email,
        email_type=frozenset({EmailType.EMAIL_CHANGE_REQUEST}),
        status=EmailStatus.PENDING,
        order_by=OrderBy.DESC,
    )

    return len(queued_emails)


class TestSuccess:
    @pytest.mark.parametrize(
        "role",
        [
            pytest.param(UserRole.SYSTEM_ADMIN, id="system_admin"),
            pytest.param(UserRole.DIRECTOR, id="director"),
            pytest.param(UserRole.TEACHER, id="teacher"),
            pytest.param(UserRole.STUDENT, id="student"),
        ],
    )
    async def test_request_email_change_any_role_returns_202_and_saves_request(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        user_id, headers = await _create_user_with_header(test_db_session, role=role)

        response = await integration_client.post(
            URL, headers=headers, json={"new_email": NEW_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )
        queued_emails = await email_repository.get_by_recipient_email(
            test_db_session,
            NEW_EMAIL,
            email_type=frozenset({EmailType.EMAIL_CHANGE_REQUEST}),
            status=EmailStatus.PENDING,
            order_by=OrderBy.DESC,
        )

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert email_change is not None
        assert email_change.new_email == NEW_EMAIL
        assert len(queued_emails) == 1
        assert queued_emails[0].triggered_by == user_id

    @pytest.mark.parametrize(
        "user_status",
        [
            pytest.param(UserStatus.GRADUATED, id="graduated"),
            pytest.param(UserStatus.EXPELLED, id="expelled"),
            pytest.param(UserStatus.WITHDRAWN, id="withdrawn"),
        ],
    )
    async def test_request_email_change_former_student_returns_202(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        user_status: UserStatus,
    ) -> None:
        _, headers = await _create_user_with_header(
            test_db_session, user_status=user_status
        )

        response = await integration_client.post(
            URL, headers=headers, json={"new_email": NEW_EMAIL}
        )

        assert response.status_code == status.HTTP_202_ACCEPTED


class TestNoChange:
    async def test_request_email_change_current_email_returns_202_and_saves_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user_id, headers = await _create_user_with_header(
            test_db_session, email=CURRENT_EMAIL
        )

        response = await integration_client.post(
            URL, headers=headers, json={"new_email": CURRENT_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_202_ACCEPTED
        assert email_change is None
        assert await _count_queued_emails(test_db_session, CURRENT_EMAIL) == 0


class TestAuth:
    async def test_request_email_change_without_token_returns_401(
        self, integration_client: AsyncClient
    ) -> None:
        response = await integration_client.post(URL, json={"new_email": NEW_EMAIL})

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == "INVALID_ACCESS_TOKEN"

    async def test_request_email_change_inactive_user_returns_401_and_saves_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        user_id, headers = await _create_user_with_header(
            test_db_session, user_status=UserStatus.INACTIVE
        )

        response = await integration_client.post(
            URL, headers=headers, json={"new_email": NEW_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == "ACCOUNT_INACTIVE"
        assert email_change is None
        assert await _count_queued_emails(test_db_session, NEW_EMAIL) == 0


class TestRejectedRequests:
    async def test_request_email_change_taken_email_returns_409_and_saves_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        await make_user(test_db_session, email=TAKEN_EMAIL)
        user_id, headers = await _create_user_with_header(test_db_session)

        response = await integration_client.post(
            URL, headers=headers, json={"new_email": TAKEN_EMAIL}
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["error_code"] == "EMAIL_ALREADY_TAKEN"
        assert email_change is None
        assert await _count_queued_emails(test_db_session, TAKEN_EMAIL) == 0
