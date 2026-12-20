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

STUDENTS_URL = "/admin/users/students"

RATE_LIMIT_PER_MINUTE = 15
RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"

FILTER_FIELDS = ["first_name", "last_name", "phone_number", "email"]

NON_ADMIN_ROLES = [UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT]

FILTER_MAX_LENGTH = 20

FILTER_LENGTH_BOUNDARIES = [
    pytest.param(filter_field, filter_length, id=f"{filter_field}_{boundary}")
    for filter_field, min_length in (
        ("first_name", 2),
        ("last_name", 2),
        ("phone_number", 3),
        ("email", 3),
    )
    for boundary, filter_length in (
        ("min_length", min_length),
        ("max_length", FILTER_MAX_LENGTH),
    )
]


async def _get_students(client: AsyncClient, headers: dict[str, str]) -> Response:
    return await client.get(STUDENTS_URL, headers=headers)


class TestSuccessFlow:
    async def test_list_students_returns_paginated_response(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        student = await make_user(test_db_session, role=UserRole.STUDENT)
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        await make_user(test_db_session, role=UserRole.TEACHER)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL,
            params={"sort_by": "created_at", "order": "desc", "skip": 0, "limit": 10},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert [item["id"] for item in response_data["items"]] == [student.id]
        assert response_data["total"] == 1
        assert response_data["skip"] == 0
        assert response_data["limit"] == 10
        assert response_data["has_more"] is False

    async def test_list_students_returns_only_list_fields(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        student = await make_user(test_db_session, role=UserRole.STUDENT)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STUDENTS_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["items"] == [
            {
                "id": student.id,
                "first_name": student.first_name,
                "last_name": student.last_name,
                "middle_name": student.middle_name,
                "status": student.status,
            }
        ]

    async def test_list_students_without_query_params_uses_default_pagination(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STUDENTS_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["skip"] == 0
        assert response.json()["limit"] == 10

    async def test_list_students_when_no_students_exist_returns_empty_page(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STUDENTS_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["items"] == []
        assert response.json()["total"] == 0
        assert response.json()["has_more"] is False


class TestAuth:
    async def test_list_students_without_access_token_raises_401(
        self, integration_client: AsyncClient
    ) -> None:
        response = await integration_client.get(STUDENTS_URL)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == InvalidAccessTokenError.error_code

    @pytest.mark.parametrize(
        "role", NON_ADMIN_ROLES, ids=[role.value for role in NON_ADMIN_ROLES]
    )
    async def test_list_students_non_system_admin_role_returns_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role)
        headers = await make_auth_header(test_db_session, user)

        response = await integration_client.get(STUDENTS_URL, headers=headers)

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
    async def test_list_students_with_filter_returns_only_matching_students(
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

        matching_student = await make_user(
            test_db_session, role=UserRole.STUDENT, **matching_fields
        )
        await make_user(test_db_session, role=UserRole.STUDENT, **non_matching_fields)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL, params={filter_field: filter_value}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["total"] == 1
        assert [item["id"] for item in response.json()["items"]] == [
            matching_student.id
        ]

    async def test_list_students_with_padded_filter_matches_trimmed_value(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        matching_student = await make_user(
            test_db_session, role=UserRole.STUDENT, first_name="Umar"
        )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL, params={"first_name": " umar "}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert [item["id"] for item in response.json()["items"]] == [
            matching_student.id
        ]

    async def test_list_students_with_skip_and_limit_returns_requested_slice(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        await make_user(test_db_session, role=UserRole.STUDENT, first_name="Aziz")
        middle_student = await make_user(
            test_db_session, role=UserRole.STUDENT, first_name="Behruz"
        )
        await make_user(test_db_session, role=UserRole.STUDENT, first_name="Shavkat")
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL,
            params={"sort_by": "first_name", "order": "asc", "skip": 1, "limit": 1},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert [item["id"] for item in response_data["items"]] == [middle_student.id]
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
    async def test_list_students_with_sort_params_returns_requested_order(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        order: str,
        expected_first_names: list[str],
    ) -> None:
        for first_name in ("Shavkat", "Aziz", "Behruz"):
            await make_user(
                test_db_session, role=UserRole.STUDENT, first_name=first_name
            )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL,
            params={"sort_by": "first_name", "order": order},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK
        assert [
            item["first_name"] for item in response.json()["items"]
        ] == expected_first_names

    async def test_list_students_with_filters_sorting_and_pagination_combined_returns_slice(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        for first_name in ("Umarali", "Umarbek", "Umarjon"):
            await make_user(
                test_db_session,
                role=UserRole.STUDENT,
                first_name=first_name,
                last_name="Mirzoev",
            )
        await make_user(
            test_db_session,
            role=UserRole.STUDENT,
            first_name="Umarxon",
            last_name="Karimov",
        )
        await make_user(
            test_db_session,
            role=UserRole.STUDENT,
            first_name="Shavkat",
            last_name="Mirzoev",
        )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL,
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

    @pytest.mark.parametrize(
        "wildcard_value", ["%%%", "___"], ids=["percent", "underscore"]
    )
    @pytest.mark.parametrize("filter_field", FILTER_FIELDS, ids=FILTER_FIELDS)
    async def test_list_students_with_wildcard_filter_matches_literally_returns_no_students(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
        wildcard_value: str,
    ) -> None:
        await make_user(test_db_session, role=UserRole.STUDENT)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL, params={filter_field: wildcard_value}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["items"] == []
        assert response.json()["total"] == 0

    async def test_list_students_with_spaced_phone_filter_matches_stored_number(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        matching_student = await make_user(
            test_db_session, role=UserRole.STUDENT, phone_number="+992111111111"
        )
        await make_user(
            test_db_session, role=UserRole.STUDENT, phone_number="+992222222222"
        )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL, params={"phone_number": "992 111"}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert [item["id"] for item in response.json()["items"]] == [
            matching_student.id
        ]


class TestValidation:
    @pytest.mark.parametrize("filter_field", FILTER_FIELDS, ids=FILTER_FIELDS)
    async def test_list_students_with_whitespace_only_filter_raises_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL, params={filter_field: "   "}, headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE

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
    async def test_list_students_with_invalid_query_params_raises_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        params: dict[str, str | int],
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL, params=params, headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE

    @pytest.mark.parametrize(
        "params",
        [
            pytest.param({"skip": 1_000}, id="skip_at_cap"),
            pytest.param({"limit": 1}, id="limit_at_min"),
            pytest.param({"limit": 100}, id="limit_at_max"),
        ],
    )
    async def test_list_students_with_boundary_pagination_values_returns_200(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        params: dict[str, int],
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL, params=params, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK

        for key, value in params.items():
            assert response.json()[key] == value

    @pytest.mark.parametrize(
        ("filter_field", "filter_length"), FILTER_LENGTH_BOUNDARIES
    )
    async def test_list_students_with_boundary_filter_length_returns_200(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
        filter_length: int,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL, params={filter_field: "a" * filter_length}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK

    @pytest.mark.parametrize("filter_field", FILTER_FIELDS, ids=FILTER_FIELDS)
    async def test_list_students_with_control_character_filter_raises_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STUDENTS_URL, params={filter_field: "abc\x00def"}, headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE


class TestRateLimiting:
    async def test_list_students_sixteenth_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        limiter_on: None,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        allowed_statuses = [
            (await _get_students(integration_client, headers)).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]

        limited_response = await _get_students(integration_client, headers)

        assert allowed_statuses == [status.HTTP_200_OK] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
