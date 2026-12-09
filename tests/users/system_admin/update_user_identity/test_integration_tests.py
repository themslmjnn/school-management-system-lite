import itertools
from typing import Any

import pytest
from fastapi import status
from httpx import AsyncClient, Response
from pytest_mock import MockerFixture
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.core.exceptions.exceptions import AccessDeniedError
from school_management_system_lite.core.redis.cache_keys import UsersCacheKeys
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole
from school_management_system_lite.users.utils.exceptions import (
    PhoneNumberAlreadyTakenError,
    UserNotFoundError,
)
from tests.factories import make_user
from tests.helpers import make_auth_header

pytestmark = pytest.mark.usefixtures("mock_send_admin_identity_override_email")

UNKNOWN_USER_ID = 999999
MAX_USER_ID = 2147483647
UPDATED_FIRST_NAME = "Updated-Firstname"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"
RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 7

IDENTITY_FIELDS = (
    "first_name",
    "last_name",
    "middle_name",
    "address",
    "phone_number",
)

UPDATABLE_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)
NON_ADMIN_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)

PHONE_OWNER_ROLES = (
    UserRole.SYSTEM_ADMIN,
    UserRole.DIRECTOR,
    UserRole.TEACHER,
    UserRole.STUDENT,
)

PHONE_OWNER_AND_TARGET_ROLE_PAIRS = [
    pytest.param(
        phone_owner_role,
        target_role,
        id=f"{phone_owner_role.name.lower()}_owns_phone-{target_role.name.lower()}_updated",
    )
    for phone_owner_role, target_role in itertools.product(
        PHONE_OWNER_ROLES, UPDATABLE_ROLES
    )
]

INVALID_BODY_REQUESTS = [
    pytest.param(
        {"json": {"email": "new_email@example.com"}}, id="unknown_field_email"
    ),
    pytest.param({"json": {"role": "director"}}, id="unknown_field_role"),
    pytest.param({"json": {"first_name": None}}, id="null_first_name"),
    pytest.param({"json": {"last_name": None}}, id="null_last_name"),
    pytest.param({"json": {"phone_number": None}}, id="null_phone_number"),
    pytest.param({"json": {"first_name": "A1"}}, id="invalid_first_name"),
    pytest.param({}, id="missing_body"),
]


def identity_url(user_id: int) -> str:
    return f"/admin/users/{user_id}/identity"


def _user_cache_keys(user_id: int) -> tuple[str, ...]:
    return (
        UsersCacheKeys.student_detailed_response_key_admin(user_id),
        UsersCacheKeys.staff_detailed_response_key_admin(user_id),
        UsersCacheKeys.detailed_response_key_staff(user_id),
        UsersCacheKeys.detailed_response_key_self(user_id),
    )


async def _send_identity_updates(
    client: AsyncClient,
    user_id: int,
    headers: dict[str, str],
    request_count: int,
) -> list[Response]:
    return [
        await client.patch(
            identity_url(user_id),
            headers=headers,
            json={"first_name": UPDATED_FIRST_NAME},
        )
        for _ in range(request_count)
    ]


def _fail_user_commit_with_integrity_error(mocker: MockerFixture) -> None:
    original_commit = AsyncSession.commit

    async def _commit(session: AsyncSession) -> None:
        if any(isinstance(instance, User) for instance in session.dirty):
            raise IntegrityError("UPDATE users", {}, Exception("other constraint"))

        await original_commit(session)

    mocker.patch.object(AsyncSession, "commit", _commit)


class TestSuccess:
    async def test_update_identity_with_all_fields_returns_204_and_saves_data(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        teacher: User,
    ) -> None:
        payload = {
            "first_name": UPDATED_FIRST_NAME,
            "last_name": "Updated-Lastname",
            "middle_name": "Updated-Middlename",
            "address": "Updated user address",
            "phone_number": "+992111222333",
        }
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            identity_url(teacher.id), headers=headers, json=payload
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert response.content == b""

        await test_db_session.refresh(teacher)

        for field, expected_value in payload.items():
            assert getattr(teacher, field) == expected_value

    async def test_update_identity_with_null_optional_fields_clears_them(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        teacher: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            identity_url(teacher.id),
            headers=headers,
            json={"middle_name": None, "address": None},
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT

        await test_db_session.refresh(teacher)

        assert teacher.middle_name is None
        assert teacher.address is None

    async def test_update_identity_with_empty_body_returns_204_and_changes_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        teacher: User,
    ) -> None:
        original_values = {field: getattr(teacher, field) for field in IDENTITY_FIELDS}
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            identity_url(teacher.id), headers=headers, json={}
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT

        await test_db_session.refresh(teacher)

        for field, original_value in original_values.items():
            assert getattr(teacher, field) == original_value

    async def test_update_identity_without_redis_returns_204_and_saves_data(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        teacher: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            identity_url(teacher.id),
            headers=headers,
            json={"first_name": UPDATED_FIRST_NAME},
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT

        await test_db_session.refresh(teacher)

        assert teacher.first_name == UPDATED_FIRST_NAME


class TestCacheHandling:
    async def test_update_identity_with_new_value_removes_cached_user_keys(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        test_redis_client: Redis,
        system_admin: User,
        teacher: User,
    ) -> None:
        cache_keys = _user_cache_keys(teacher.id)

        for cache_key in cache_keys:
            await test_redis_client.set(cache_key, "cached")

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            identity_url(teacher.id),
            headers=headers,
            json={"first_name": UPDATED_FIRST_NAME},
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert await test_redis_client.exists(*cache_keys) == 0


class TestAuth:
    async def test_update_identity_without_token_returns_401(
        self, integration_client: AsyncClient
    ) -> None:
        response = await integration_client.patch(
            identity_url(UNKNOWN_USER_ID),
            json={"first_name": UPDATED_FIRST_NAME},
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response.json()["error_code"]
            == auth_exceptions.InvalidAccessTokenError.error_code
        )

    @pytest.mark.parametrize(
        "caller_role",
        NON_ADMIN_ROLES,
        ids=[role.value for role in NON_ADMIN_ROLES],
    )
    async def test_update_identity_by_non_admin_returns_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        caller_role: UserRole,
    ) -> None:
        caller = await make_user(test_db_session, role=caller_role)
        headers = await make_auth_header(test_db_session, caller)

        response = await integration_client.patch(
            identity_url(UNKNOWN_USER_ID),
            headers=headers,
            json={"first_name": UPDATED_FIRST_NAME},
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["error_code"] == AccessDeniedError.error_code


class TestDBConstraints:
    @pytest.mark.parametrize(
        ["phone_owner_role", "target_role"], PHONE_OWNER_AND_TARGET_ROLE_PAIRS
    )
    async def test_update_identity_with_taken_phone_returns_409(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        phone_owner_role: UserRole,
        target_role: UserRole,
    ) -> None:
        phone_owner = await make_user(test_db_session, role=phone_owner_role)
        target_user = await make_user(test_db_session, role=target_role)
        headers = await make_auth_header(test_db_session, system_admin)

        await test_db_session.commit()

        original_first_name = target_user.first_name
        original_phone_number = target_user.phone_number

        response = await integration_client.patch(
            identity_url(target_user.id),
            headers=headers,
            json={
                "first_name": UPDATED_FIRST_NAME,
                "phone_number": phone_owner.phone_number,
            },
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["error_code"] == PhoneNumberAlreadyTakenError.error_code

        await test_db_session.refresh(target_user)

        assert target_user.first_name == original_first_name
        assert target_user.phone_number == original_phone_number


class TestFailureHandling:
    async def test_update_identity_with_other_integrity_error_returns_500(
        self,
        test_db_session: AsyncSession,
        server_error_client: AsyncClient,
        no_redis: None,
        mocker: MockerFixture,
        system_admin: User,
        teacher: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        _fail_user_commit_with_integrity_error(mocker)

        response = await server_error_client.patch(
            identity_url(teacher.id),
            headers=headers,
            json={"first_name": UPDATED_FIRST_NAME},
        )

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json()["error_code"] == INTERNAL_SERVER_ERROR_CODE


class TestBodyValidation:
    @pytest.mark.parametrize("request_kwargs", INVALID_BODY_REQUESTS)
    async def test_update_identity_with_invalid_body_returns_422_and_changes_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        teacher: User,
        request_kwargs: dict[str, Any],
    ) -> None:
        original_first_name = teacher.first_name
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            identity_url(teacher.id), headers=headers, **request_kwargs
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE

        await test_db_session.refresh(teacher)

        assert teacher.first_name == original_first_name


class TestPathValidation:
    @pytest.mark.parametrize(
        "invalid_user_id",
        ["0", "-1", str(MAX_USER_ID + 1), "abc"],
        ids=["zero", "negative", "above_upper_limit", "not_an_integer"],
    )
    async def test_update_identity_with_invalid_user_id_returns_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        invalid_user_id: str,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            f"/admin/users/{invalid_user_id}/identity",
            headers=headers,
            json={"first_name": UPDATED_FIRST_NAME},
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        response_body = response.json()

        assert response_body["error_code"] == VALIDATION_ERROR_CODE
        assert response_body["errors"][0]["field"] == "path -> user_id"


class TestEligibleUsers:
    @pytest.mark.parametrize(
        "unknown_user_id",
        [UNKNOWN_USER_ID, MAX_USER_ID],
        ids=["unknown_id", "upper_id_limit"],
    )
    async def test_update_identity_of_unknown_user_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
        unknown_user_id: int,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            identity_url(unknown_user_id),
            headers=headers,
            json={"first_name": UPDATED_FIRST_NAME},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == UserNotFoundError.error_code

    async def test_update_identity_of_own_admin_account_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
    ) -> None:
        original_first_name = system_admin.first_name
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            identity_url(system_admin.id),
            headers=headers,
            json={"first_name": UPDATED_FIRST_NAME},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == UserNotFoundError.error_code

        await test_db_session.refresh(system_admin)

        assert system_admin.first_name == original_first_name

    async def test_update_identity_of_another_admin_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        no_redis: None,
        system_admin: User,
    ) -> None:
        other_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        original_first_name = other_admin.first_name
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            identity_url(other_admin.id),
            headers=headers,
            json={"first_name": UPDATED_FIRST_NAME},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == UserNotFoundError.error_code

        await test_db_session.refresh(other_admin)

        assert other_admin.first_name == original_first_name


class TestRateLimit:
    async def test_update_identity_eighth_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        limiter_on: None,
        no_redis: None,
        system_admin: User,
        teacher: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        responses = await _send_identity_updates(
            integration_client, teacher.id, headers, RATE_LIMIT_PER_MINUTE + 1
        )

        allowed_statuses = [response.status_code for response in responses[:-1]]
        limited_response = responses[-1]

        assert allowed_statuses == [status.HTTP_204_NO_CONTENT] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE

    async def test_update_identity_rate_limit_is_per_user(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        limiter_on: None,
        no_redis: None,
        system_admin: User,
        teacher: User,
    ) -> None:
        second_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        first_headers = await make_auth_header(test_db_session, system_admin)
        second_headers = await make_auth_header(test_db_session, second_admin)

        first_admin_responses = await _send_identity_updates(
            integration_client,
            teacher.id,
            first_headers,
            RATE_LIMIT_PER_MINUTE + 1,
        )
        second_admin_responses = await _send_identity_updates(
            integration_client, teacher.id, second_headers, 1
        )

        assert (
            first_admin_responses[-1].status_code == status.HTTP_429_TOO_MANY_REQUESTS
        )
        assert second_admin_responses[0].status_code == status.HTTP_204_NO_CONTENT
