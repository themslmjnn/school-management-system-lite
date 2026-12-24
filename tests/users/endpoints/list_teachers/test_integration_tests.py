from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.core.exceptions.exceptions import AccessDeniedError
from school_management_system_lite.core.pagination.schemas import MAX_LIMIT, MAX_SKIP
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user
from tests.helpers import make_auth_header

TEACHERS_URL = "/director/users/teachers"

BASE_CREATED_AT = datetime(2026, 1, 1, tzinfo=UTC)

FILTER_MAX_LENGTH = 20

RATE_LIMIT_PER_MINUTE = 15
RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"


def _created_at(day: int) -> datetime:
    return BASE_CREATED_AT + timedelta(days=day)


def _phone_numbers(response_data: dict[str, Any]) -> list[str]:
    return [item["phone_number"] for item in response_data["items"]]


class TestSuccessFlow:
    async def test_list_teachers_with_valid_request_returns_paginated_shape(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
    ) -> None:
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)

        headers = await make_auth_header(test_db_session, director)

        response = await integration_client.get(
            TEACHERS_URL, params={"skip": 0, "limit": 10}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert response_data["total"] == 1
        assert response_data["skip"] == 0
        assert response_data["limit"] == 10
        assert response_data["has_more"] is False
        assert len(response_data["items"]) == 1

        item = response_data["items"][0]

        assert set(item) == {
            "first_name",
            "last_name",
            "middle_name",
            "phone_number",
            "status",
        }
        assert item["first_name"] == teacher.first_name
        assert item["last_name"] == teacher.last_name
        assert item["middle_name"] == teacher.middle_name
        assert item["phone_number"] == teacher.phone_number
        assert item["status"] == teacher.status.value

    @pytest.mark.parametrize(
        ("sort_by", "order", "expected_positions"),
        [
            ("created_at", "asc", (0, 1, 2)),
            ("created_at", "desc", (2, 1, 0)),
            ("first_name", "asc", (1, 2, 0)),
            ("first_name", "desc", (0, 2, 1)),
            ("last_name", "asc", (2, 1, 0)),
            ("last_name", "desc", (0, 1, 2)),
            ("status", "asc", (1, 0, 2)),
            ("status", "desc", (2, 0, 1)),
        ],
        ids=[
            "created_at-asc",
            "created_at-desc",
            "first_name-asc",
            "first_name-desc",
            "last_name-asc",
            "last_name-desc",
            "status-asc",
            "status-desc",
        ],
    )
    async def test_list_teachers_with_sort_and_order_returns_sorted_items(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
        sort_by: str,
        order: str,
        expected_positions: tuple[int, int, int],
    ) -> None:
        first_names = ("Camila", "Aziza", "Bella")
        last_names = ("Mirzoev", "Idrisov", "Aliev")
        statuses = (
            UserStatus.INACTIVE,
            UserStatus.ACTIVE,
            UserStatus.PENDING_ACTIVATION,
        )

        teachers: list[User] = []

        for day, (first_name, last_name, teacher_status) in enumerate(
            zip(first_names, last_names, statuses, strict=True)
        ):
            teachers.append(
                await make_user(
                    test_db_session,
                    role=UserRole.TEACHER,
                    status=teacher_status,
                    first_name=first_name,
                    last_name=last_name,
                    created_at=_created_at(day),
                )
            )

        headers = await make_auth_header(test_db_session, director)

        response = await integration_client.get(
            TEACHERS_URL,
            params={"sort_by": sort_by, "order": order},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK
        assert _phone_numbers(response.json()) == [
            teachers[position].phone_number for position in expected_positions
        ]

    async def test_list_teachers_with_skip_and_limit_returns_requested_page(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
    ) -> None:
        teachers = [
            await make_user(
                test_db_session, role=UserRole.TEACHER, created_at=_created_at(day)
            )
            for day in range(3)
        ]
        headers = await make_auth_header(test_db_session, director)

        response = await integration_client.get(
            TEACHERS_URL,
            params={"sort_by": "created_at", "order": "asc", "skip": 1, "limit": 1},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert _phone_numbers(response_data) == [teachers[1].phone_number]
        assert response_data["total"] == 3
        assert response_data["skip"] == 1
        assert response_data["limit"] == 1
        assert response_data["has_more"] is True

    async def test_list_teachers_without_query_params_returns_newest_first(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
    ) -> None:
        older_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, created_at=_created_at(0)
        )
        newer_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, created_at=_created_at(1)
        )
        headers = await make_auth_header(test_db_session, director)

        response = await integration_client.get(TEACHERS_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert _phone_numbers(response_data) == [
            newer_teacher.phone_number,
            older_teacher.phone_number,
        ]
        assert response_data["total"] == 2


class TestFilters:
    @pytest.mark.parametrize(
        ("filter_name", "matching_value", "non_matching_value", "filter_value"),
        [
            ("first_name", "Umarali", "Shavkat", "umar"),
            ("last_name", "Mirzoev", "Misokov", "mirzo"),
            ("phone_number", "+992111111111", "+992222222222", "111"),
        ],
        ids=["first_name", "last_name", "phone_number"],
    )
    async def test_list_teachers_with_filter_returns_only_matching_teachers(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
        filter_name: str,
        matching_value: str,
        non_matching_value: str,
        filter_value: str,
    ) -> None:
        matching_fields: dict[str, Any] = {filter_name: matching_value}
        non_matching_fields: dict[str, Any] = {filter_name: non_matching_value}

        matching_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, **matching_fields
        )
        await make_user(test_db_session, role=UserRole.TEACHER, **non_matching_fields)
        headers = await make_auth_header(test_db_session, director)

        response = await integration_client.get(
            TEACHERS_URL, params={filter_name: filter_value}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert response_data["total"] == 1
        assert _phone_numbers(response_data) == [matching_teacher.phone_number]

    async def test_list_teachers_with_first_and_last_name_filters_returns_only_teachers_matching_both(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
    ) -> None:
        matching_teacher = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            first_name="Umarali",
            last_name="Mirzoev",
        )
        await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            first_name="Umarali",
            last_name="Idrisov",
        )
        await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            first_name="Shavkat",
            last_name="Mirzoev",
        )
        headers = await make_auth_header(test_db_session, director)

        response = await integration_client.get(
            TEACHERS_URL,
            params={"first_name": "umar", "last_name": "mirzo"},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert response_data["total"] == 1
        assert _phone_numbers(response_data) == [matching_teacher.phone_number]

    @pytest.mark.parametrize(
        ("filter_name", "stored_value", "filter_value"),
        [
            ("first_name", "Umarali", "  umar  "),
            ("last_name", "Mirzo Khan", "mirzo   khan"),
            ("phone_number", "+992111111111", "+992 111 111"),
        ],
        ids=[
            "first_name_surrounding_spaces",
            "last_name_repeated_inner_spaces",
            "phone_number_inner_spaces",
        ],
    )
    async def test_list_teachers_with_whitespace_in_filter_matches_normalized_value(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
        filter_name: str,
        stored_value: str,
        filter_value: str,
    ) -> None:
        matching_fields: dict[str, Any] = {filter_name: stored_value}

        matching_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, **matching_fields
        )
        await make_user(test_db_session, role=UserRole.TEACHER)
        headers = await make_auth_header(test_db_session, director)

        response = await integration_client.get(
            TEACHERS_URL, params={filter_name: filter_value}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert response_data["total"] == 1
        assert _phone_numbers(response_data) == [matching_teacher.phone_number]

    @pytest.mark.parametrize(
        ("filter_name", "filter_value"),
        [
            ("first_name", "abc"),
            ("first_name", "a" * FILTER_MAX_LENGTH),
            ("first_name", "  " + "a" * FILTER_MAX_LENGTH + "  "),
            ("last_name", "abc"),
            ("last_name", "a" * FILTER_MAX_LENGTH),
            ("last_name", "  " + "a" * FILTER_MAX_LENGTH + "  "),
            ("phone_number", "111"),
            ("phone_number", "1" * FILTER_MAX_LENGTH),
            ("phone_number", "  " + "1" * FILTER_MAX_LENGTH + "  "),
        ],
        ids=[
            "first_name_min_length",
            "first_name_max_length",
            "first_name_max_length_with_padding",
            "last_name_min_length",
            "last_name_max_length",
            "last_name_max_length_with_padding",
            "phone_number_min_length",
            "phone_number_max_length",
            "phone_number_max_length_with_padding",
        ],
    )
    async def test_list_teachers_with_filter_at_length_boundary_returns_200(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
        filter_name: str,
        filter_value: str,
    ) -> None:
        headers = await make_auth_header(test_db_session, director)

        response = await integration_client.get(
            TEACHERS_URL, params={filter_name: filter_value}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK


class TestRejectedRequests:
    @pytest.mark.parametrize(
        "query_params",
        [
            {"first_name": "ab"},
            {"first_name": "a" * (FILTER_MAX_LENGTH + 1)},
            {"first_name": "   "},
            {"first_name": "umar\x07"},
            {"last_name": "ab"},
            {"last_name": "a" * (FILTER_MAX_LENGTH + 1)},
            {"last_name": "   "},
            {"last_name": "mirzo\x07"},
            {"phone_number": "12"},
            {"phone_number": "1" * (FILTER_MAX_LENGTH + 1)},
            {"phone_number": "   "},
            {"phone_number": "1 2"},
            {"phone_number": "+992\x07111"},
            {"skip": -1},
            {"skip": MAX_SKIP + 1},
            {"limit": 0},
            {"limit": MAX_LIMIT + 1},
            {"sort_by": "password_hash"},
            {"order": "sideways"},
        ],
        ids=[
            "first_name_too_short",
            "first_name_too_long",
            "first_name_whitespace_only",
            "first_name_control_character",
            "last_name_too_short",
            "last_name_too_long",
            "last_name_whitespace_only",
            "last_name_control_character",
            "phone_number_too_short",
            "phone_number_too_long",
            "phone_number_whitespace_only",
            "phone_number_too_short_after_space_removal",
            "phone_number_control_character",
            "skip_negative",
            "skip_above_max",
            "limit_zero",
            "limit_above_max",
            "unknown_sort_by",
            "unknown_order",
        ],
    )
    async def test_list_teachers_with_invalid_query_params_returns_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
        query_params: dict[str, str | int],
    ) -> None:
        headers = await make_auth_header(test_db_session, director)

        response = await integration_client.get(
            TEACHERS_URL, params=query_params, headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == "VALIDATION_ERROR"


class TestAuth:
    async def test_list_teachers_without_access_token_returns_401(
        self, integration_client: AsyncClient
    ) -> None:
        response = await integration_client.get(TEACHERS_URL)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response.json()["error_code"]
            == auth_exceptions.InvalidAccessTokenError.error_code
        )

    @pytest.mark.parametrize(
        "role",
        [UserRole.SYSTEM_ADMIN, UserRole.TEACHER, UserRole.STUDENT],
        ids=["system_admin", "teacher", "student"],
    )
    async def test_list_teachers_non_director_roles_returns_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role)

        headers = await make_auth_header(test_db_session, user)

        response = await integration_client.get(TEACHERS_URL, headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["error_code"] == AccessDeniedError.error_code


class TestRateLimiting:
    async def test_list_staff_members_sixteenth_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        director: User,
        limiter_on: None,
    ) -> None:
        headers = await make_auth_header(test_db_session, director)

        allowed_statuses = [
            (await integration_client.get(TEACHERS_URL, headers=headers)).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]

        limited_response = await integration_client.get(TEACHERS_URL, headers=headers)

        assert allowed_statuses == [status.HTTP_200_OK] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
