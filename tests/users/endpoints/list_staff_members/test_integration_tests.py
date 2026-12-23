from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import status
from httpx import AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.utils.exceptions import InvalidAccessTokenError
from school_management_system_lite.core.exceptions.exceptions import AccessDeniedError
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole
from tests.factories import make_user
from tests.helpers import make_auth_header

STAFF_URL = "/admin/users/staff"

BASE_CREATED_AT = datetime(2024, 1, 1, tzinfo=UTC)

RATE_LIMIT_PER_MINUTE = 15
RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"

FILTER_FIELDS = ["first_name", "last_name", "phone_number", "email"]

NON_ADMIN_ROLES = [UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT]


async def _get_staff(client: AsyncClient, headers: dict[str, str]) -> Response:
    return await client.get(STAFF_URL, headers=headers)


class TestSuccessFlow:
    async def test_list_staff_members_returns_paginated_response(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL,
            params={"sort_by": "created_at", "order": "desc", "skip": 0, "limit": 10},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert [item["id"] for item in response_data["items"]] == [teacher.id]
        assert response_data["total"] == 1
        assert response_data["skip"] == 0
        assert response_data["limit"] == 10
        assert response_data["has_more"] is False

    async def test_list_staff_members_returns_only_list_fields(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STAFF_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["items"] == [
            {
                "id": director.id,
                "first_name": director.first_name,
                "last_name": director.last_name,
                "middle_name": director.middle_name,
                "role": director.role,
                "status": director.status,
            }
        ]

    async def test_list_staff_members_without_query_params_uses_default_pagination(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STAFF_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["skip"] == 0
        assert response.json()["limit"] == 10

    async def test_list_staff_members_when_no_staff_exist_returns_empty_page(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STAFF_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["items"] == []
        assert response.json()["total"] == 0
        assert response.json()["has_more"] is False


class TestAuth:
    async def test_list_staff_members_without_access_token_raises_401(
        self, integration_client: AsyncClient
    ) -> None:
        response = await integration_client.get(STAFF_URL)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == InvalidAccessTokenError.error_code

    @pytest.mark.parametrize(
        "role", NON_ADMIN_ROLES, ids=[role.value for role in NON_ADMIN_ROLES]
    )
    async def test_list_staff_members_non_system_admin_role_raises_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role)
        headers = await make_auth_header(test_db_session, user)

        response = await integration_client.get(STAFF_URL, headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["error_code"] == AccessDeniedError.error_code


class TestQueryWiring:
    @pytest.mark.parametrize(
        ("filter_field", "matching_value", "non_matching_value", "filter_value"),
        [
            pytest.param("first_name", "Umarali", "Shavkat", "umar", id="first_name"),
            pytest.param("last_name", "Mirzoev", "Misokov", "mirzo", id="last_name"),
            pytest.param(
                "phone_number",
                "+992111111111",
                "+992222222222",
                "111",
                id="phone_number",
            ),
            pytest.param(
                "email", "umar@gmail.com", "shavkat@gmail.com", "umar", id="email"
            ),
        ],
    )
    async def test_list_staff_members_with_filter_returns_only_matching_staff(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
        matching_value: str,
        non_matching_value: str,
        filter_value: str,
    ) -> None:
        matching_fields: dict[str, Any] = {filter_field: matching_value}
        non_matching_fields: dict[str, Any] = {filter_field: non_matching_value}

        matching_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, **matching_fields
        )
        await make_user(test_db_session, role=UserRole.TEACHER, **non_matching_fields)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params={filter_field: filter_value}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["total"] == 1
        assert [item["id"] for item in response.json()["items"]] == [
            matching_teacher.id
        ]

    async def test_list_staff_members_with_padded_filter_matches_trimmed_value(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        matching_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, first_name="Umar"
        )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params={"first_name": " umar "}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert [item["id"] for item in response.json()["items"]] == [
            matching_teacher.id
        ]

    async def test_list_staff_members_with_skip_and_limit_returns_requested_slice(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        await make_user(test_db_session, role=UserRole.TEACHER, first_name="Aziz")
        middle_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, first_name="Behruz"
        )
        await make_user(test_db_session, role=UserRole.TEACHER, first_name="Shavkat")
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL,
            params={"sort_by": "first_name", "order": "asc", "skip": 1, "limit": 1},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert [item["id"] for item in response_data["items"]] == [middle_teacher.id]
        assert response_data["total"] == 3
        assert response_data["skip"] == 1
        assert response_data["limit"] == 1
        assert response_data["has_more"] is True

    @pytest.mark.parametrize(
        ("order", "expected_first_names"),
        [
            pytest.param("asc", ["Aziz", "Behruz", "Shavkat"], id="asc"),
            pytest.param("desc", ["Shavkat", "Behruz", "Aziz"], id="desc"),
        ],
    )
    async def test_list_staff_members_with_sort_params_returns_requested_order(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        order: str,
        expected_first_names: list[str],
    ) -> None:
        for first_name in ("Shavkat", "Aziz", "Behruz"):
            await make_user(
                test_db_session, role=UserRole.TEACHER, first_name=first_name
            )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL,
            params={"sort_by": "first_name", "order": order},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK
        assert [
            item["first_name"] for item in response.json()["items"]
        ] == expected_first_names

    async def test_list_staff_members_with_filters_sorting_and_pagination_combined_returns_slice(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        for first_name in ("Umarali", "Umarbek", "Umarjon"):
            await make_user(
                test_db_session,
                role=UserRole.TEACHER,
                first_name=first_name,
                last_name="Mirzoev",
            )
        await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            first_name="Shavkat",
            last_name="Mirzoev",
        )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL,
            params={
                "first_name": "umar",
                "last_name": "mirzo",
                "sort_by": "first_name",
                "order": "desc",
                "skip": 1,
                "limit": 1,
            },
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert [item["first_name"] for item in response_data["items"]] == ["Umarbek"]
        assert response_data["total"] == 3
        assert response_data["skip"] == 1
        assert response_data["limit"] == 1
        assert response_data["has_more"] is True

    async def test_list_staff_members_without_sort_params_returns_newest_first(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        newest_teacher = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            created_at=BASE_CREATED_AT + timedelta(days=2),
        )
        oldest_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, created_at=BASE_CREATED_AT
        )
        middle_teacher = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            created_at=BASE_CREATED_AT + timedelta(days=1),
        )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STAFF_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert [item["id"] for item in response.json()["items"]] == [
            newest_teacher.id,
            middle_teacher.id,
            oldest_teacher.id,
        ]

    async def test_list_staff_members_with_spaced_phone_filter_matches_stored_number(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        matching_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, phone_number="+992111222333"
        )
        await make_user(
            test_db_session, role=UserRole.TEACHER, phone_number="+992444555666"
        )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params={"phone_number": "111 222"}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert [item["id"] for item in response.json()["items"]] == [
            matching_teacher.id
        ]


class TestValidation:
    @pytest.mark.parametrize("filter_field", FILTER_FIELDS, ids=FILTER_FIELDS)
    async def test_list_staff_members_with_whitespace_only_filter_raises_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params={filter_field: "   "}, headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == "VALIDATION_ERROR"

    @pytest.mark.parametrize(
        "params",
        [
            pytest.param({"sort_by": "unknown"}, id="unknown_sort_by"),
            pytest.param({"order": "sideways"}, id="unknown_order"),
            pytest.param({"skip": -1}, id="negative_skip"),
            pytest.param({"skip": 1_001}, id="skip_above_cap"),
            pytest.param({"limit": 0}, id="limit_below_min"),
            pytest.param({"limit": 101}, id="limit_above_max"),
            pytest.param({"first_name": "a"}, id="first_name_too_short"),
            pytest.param({"last_name": "a"}, id="last_name_too_short"),
            pytest.param({"phone_number": "12"}, id="phone_number_too_short"),
            pytest.param({"email": "ab"}, id="email_too_short"),
            pytest.param({"first_name": "a" * 21}, id="first_name_too_long"),
            pytest.param({"last_name": "a" * 21}, id="last_name_too_long"),
            pytest.param({"phone_number": "1" * 21}, id="phone_number_too_long"),
            pytest.param({"email": "a" * 21}, id="email_too_long"),
        ],
    )
    async def test_list_staff_members_with_invalid_query_params_raises_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        params: dict[str, str | int],
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params=params, headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == "VALIDATION_ERROR"

    @pytest.mark.parametrize(
        "params",
        [
            pytest.param({"skip": 1_000}, id="skip_at_cap"),
            pytest.param({"limit": 1}, id="limit_at_min"),
            pytest.param({"limit": 100}, id="limit_at_max"),
        ],
    )
    async def test_list_staff_members_with_boundary_pagination_values_returns_200(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        params: dict[str, int],
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params=params, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK

        for key, value in params.items():
            assert response.json()[key] == value

    @pytest.mark.parametrize(
        ("filter_field", "filter_value"),
        [
            pytest.param("first_name", "a" * 2, id="first_name_min_length"),
            pytest.param("last_name", "a" * 2, id="last_name_min_length"),
            pytest.param("phone_number", "1" * 3, id="phone_number_min_length"),
            pytest.param("email", "a" * 3, id="email_min_length"),
            pytest.param("first_name", "a" * 20, id="first_name_max_length"),
            pytest.param("last_name", "a" * 20, id="last_name_max_length"),
            pytest.param("phone_number", "1" * 20, id="phone_number_max_length"),
            pytest.param("email", "a" * 20, id="email_max_length"),
        ],
    )
    async def test_list_staff_members_with_boundary_filter_length_returns_200(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
        filter_value: str,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params={filter_field: filter_value}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK

    @pytest.mark.parametrize("filter_field", FILTER_FIELDS, ids=FILTER_FIELDS)
    async def test_list_staff_members_with_control_character_in_filter_raises_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params={filter_field: "abc\x00"}, headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == "VALIDATION_ERROR"


class TestRateLimiting:
    async def test_list_staff_members_sixteenth_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        limiter_on: None,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        allowed_statuses = [
            (await _get_staff(integration_client, headers)).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]

        limited_response = await _get_staff(integration_client, headers)

        assert allowed_statuses == [status.HTTP_200_OK] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
