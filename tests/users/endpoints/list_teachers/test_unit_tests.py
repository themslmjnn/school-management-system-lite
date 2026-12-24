from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.schemas.director import UserFiltersDirector
from school_management_system_lite.users.services import (
    director as user_service_director,
)
from school_management_system_lite.users.utils.enums import (
    UserRole,
    UserSortField,
    UserStatus,
)
from tests.factories import make_user

BASE_CREATED_AT = datetime(2026, 1, 1, tzinfo=UTC)


def _created_at(day: int) -> datetime:
    return BASE_CREATED_AT + timedelta(days=day)


class TestSuccessFlow:
    async def test_list_teachers_returns_paginated_shape(
        self, test_db_session: AsyncSession
    ) -> None:
        first_teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        second_teacher = await make_user(test_db_session, role=UserRole.TEACHER)

        teachers_response = await user_service_director.list_teachers(
            test_db_session,
            skip=0,
            limit=10,
            filters=UserFiltersDirector(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert sorted(item.id for item in teachers_response.items) == sorted(
            [first_teacher.id, second_teacher.id]
        )
        assert teachers_response.total == 2
        assert teachers_response.skip == 0
        assert teachers_response.limit == 10
        assert teachers_response.has_more is False

    async def test_list_teachers_without_teachers_returns_empty_page(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.DIRECTOR)

        teachers_response = await user_service_director.list_teachers(
            test_db_session,
            skip=0,
            limit=10,
            filters=UserFiltersDirector(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert teachers_response.items == []
        assert teachers_response.total == 0
        assert teachers_response.has_more is False


class TestHasMoreCalculation:
    @pytest.mark.parametrize(
        ("skip", "limit", "expected_item_count", "expected_has_more"),
        [
            (0, 2, 2, True),
            (0, 3, 3, False),
            (2, 2, 1, False),
            (3, 2, 0, False),
            (5, 2, 0, False),
            (0, 10, 3, False),
        ],
        ids=[
            "first_page_with_more",
            "page_ends_exactly_at_total",
            "partial_last_page",
            "skip_equals_total",
            "skip_past_total",
            "limit_exceeds_total",
        ],
    )
    async def test_list_teachers_with_skip_and_limit_sets_has_more_correctly(
        self,
        test_db_session: AsyncSession,
        skip: int,
        limit: int,
        expected_item_count: int,
        expected_has_more: bool,
    ) -> None:
        for _ in range(3):
            await make_user(test_db_session, role=UserRole.TEACHER)

        teachers_response = await user_service_director.list_teachers(
            test_db_session,
            skip=skip,
            limit=limit,
            filters=UserFiltersDirector(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert len(teachers_response.items) == expected_item_count
        assert teachers_response.total == 3
        assert teachers_response.skip == skip
        assert teachers_response.limit == limit
        assert teachers_response.has_more is expected_has_more


class TestRolesScope:
    async def test_list_teachers_with_mixed_roles_returns_only_teachers(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        await make_user(test_db_session, role=UserRole.STUDENT)

        teachers_response = await user_service_director.list_teachers(
            test_db_session,
            skip=0,
            limit=10,
            filters=UserFiltersDirector(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert [item.id for item in teachers_response.items] == [teacher.id]
        assert teachers_response.total == 1

    async def test_list_teachers_with_every_status_returns_all_teachers(
        self, test_db_session: AsyncSession
    ) -> None:
        teacher_ids = {
            (await make_user(test_db_session, role=UserRole.TEACHER, status=status)).id
            for status in UserStatus
        }

        teachers_response = await user_service_director.list_teachers(
            test_db_session,
            skip=0,
            limit=50,
            filters=UserFiltersDirector(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert {item.id for item in teachers_response.items} == teacher_ids
        assert teachers_response.total == len(UserStatus)


class TestFiltersAndSorting:
    async def test_list_teachers_with_filter_returns_only_matching_teachers(
        self, test_db_session: AsyncSession
    ) -> None:
        matching_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, first_name="Umarali"
        )
        await make_user(test_db_session, role=UserRole.TEACHER, first_name="Shavkat")

        teachers_response = await user_service_director.list_teachers(
            test_db_session,
            skip=0,
            limit=10,
            filters=UserFiltersDirector(first_name="umar"),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert [item.id for item in teachers_response.items] == [matching_teacher.id]
        assert teachers_response.total == 1

    @pytest.mark.parametrize(
        ("order", "expected_positions"),
        [(OrderBy.ASC, (1, 2, 0)), (OrderBy.DESC, (0, 2, 1))],
        ids=["asc", "desc"],
    )
    async def test_list_teachers_with_sort_and_order_returns_sorted_items(
        self,
        test_db_session: AsyncSession,
        order: OrderBy,
        expected_positions: tuple[int, int, int],
    ) -> None:
        teachers = [
            await make_user(
                test_db_session,
                role=UserRole.TEACHER,
                first_name=first_name,
                created_at=_created_at(day),
            )
            for day, first_name in enumerate(("Camila", "Aziza", "Bella"))
        ]

        teachers_response = await user_service_director.list_teachers(
            test_db_session,
            skip=0,
            limit=10,
            filters=UserFiltersDirector(),
            sort_by=UserSortField.FIRST_NAME,
            order=order,
        )

        assert [item.id for item in teachers_response.items] == [
            teachers[position].id for position in expected_positions
        ]
