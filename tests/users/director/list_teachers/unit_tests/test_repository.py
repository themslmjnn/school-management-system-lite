from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.schemas.director import UserFiltersDirector
from school_management_system_lite.users.utils.enums import (
    UserRole,
    UserSortField,
    UserStatus,
)
from tests.factories import make_user

BASE_CREATED_AT = datetime(2026, 1, 1, tzinfo=UTC)


def _created_at(day: int) -> datetime:
    return BASE_CREATED_AT + timedelta(days=day)


class TestFilters:
    async def test_list_users_with_empty_filters_returns_all_non_system_admin_users(
        self, test_db_session: AsyncSession
    ) -> None:
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        student = await make_user(test_db_session, role=UserRole.STUDENT)
        await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersDirector()
        )

        assert {user.id for user in users} == {director.id, teacher.id, student.id}
        assert total == 3

    @pytest.mark.parametrize(
        ("filter_field", "matching_values", "non_matching_value", "filter_value"),
        [
            ("first_name", ("Umarali", "Umar"), "Shavkat", "umar"),
            ("last_name", ("Mirzoev", "Mirzoev"), "Misokov", "mirzo"),
            (
                "phone_number",
                ("+992111111111", "+992111111222"),
                "+992222222222",
                "111",
            ),
        ],
        ids=["first_name", "last_name", "phone_number"],
    )
    async def test_list_users_with_filter_returns_only_matching_users(
        self,
        test_db_session: AsyncSession,
        filter_field: str,
        matching_values: tuple[str, str],
        non_matching_value: str,
        filter_value: str,
    ) -> None:
        director = await make_user(
            test_db_session,
            role=UserRole.DIRECTOR,
            **{filter_field: matching_values[0]},
        )
        teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, **{filter_field: matching_values[1]}
        )
        non_matching_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, **{filter_field: non_matching_value}
        )

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersDirector(**{filter_field: filter_value}),
        )

        user_ids = {user.id for user in users}

        assert user_ids == {director.id, teacher.id}
        assert non_matching_teacher.id not in user_ids
        assert total == 2

    async def test_list_users_with_multiple_filters_returns_users_matching_all(
        self, test_db_session: AsyncSession
    ) -> None:
        matching_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            first_name="Umarali",
            last_name="Mirzoev",
        )
        await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            first_name="Shavkat",
            last_name="Mirzoev",
        )
        await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            first_name="Umarali",
            last_name="Misokov",
        )

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersDirector(first_name="umar", last_name="mirzo"),
        )

        assert [user.id for user in users] == [matching_user.id]
        assert total == 1

    @pytest.mark.parametrize(
        ("filter_field", "filter_value"),
        [
            ("first_name", "%%%"),
            ("first_name", "___"),
            ("last_name", "%%%"),
            ("phone_number", "%%%"),
        ],
        ids=[
            "first_name_percent",
            "first_name_underscore",
            "last_name_percent",
            "phone_number_percent",
        ],
    )
    async def test_list_users_with_wildcard_characters_in_filter_matches_them_literally(
        self,
        test_db_session: AsyncSession,
        filter_field: str,
        filter_value: str,
    ) -> None:
        await make_user(test_db_session, role=UserRole.TEACHER)

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersDirector(**{filter_field: filter_value}),
        )

        assert users == []
        assert total == 0


class TestSorting:
    @pytest.mark.parametrize(
        ("sort_by", "order", "expected_positions"),
        [
            (UserSortField.CREATED_AT, OrderBy.ASC, (0, 1, 2)),
            (UserSortField.CREATED_AT, OrderBy.DESC, (2, 1, 0)),
            (UserSortField.FIRST_NAME, OrderBy.ASC, (1, 2, 0)),
            (UserSortField.FIRST_NAME, OrderBy.DESC, (0, 2, 1)),
            (UserSortField.LAST_NAME, OrderBy.ASC, (2, 1, 0)),
            (UserSortField.LAST_NAME, OrderBy.DESC, (0, 1, 2)),
        ],
        ids=[
            "created_at-asc",
            "created_at-desc",
            "first_name-asc",
            "first_name-desc",
            "last_name-asc",
            "last_name-desc",
        ],
    )
    async def test_list_users_with_sort_and_order_returns_sorted_users(
        self,
        test_db_session: AsyncSession,
        sort_by: UserSortField,
        order: OrderBy,
        expected_positions: tuple[int, int, int],
    ) -> None:
        first_names = ("Camila", "Aziza", "Bella")
        last_names = ("Mirzoev", "Idrisov", "Aliev")

        users_created = []

        for day, (first_name, last_name) in enumerate(
            zip(first_names, last_names, strict=True)
        ):
            users_created.append(
                await make_user(
                    test_db_session,
                    role=UserRole.TEACHER,
                    first_name=first_name,
                    last_name=last_name,
                    created_at=_created_at(day),
                )
            )

        users, _ = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersDirector(),
            sort_by=sort_by,
            order=order,
        )

        assert [user.id for user in users] == [
            users_created[position].id for position in expected_positions
        ]

    @pytest.mark.parametrize("order", [OrderBy.ASC, OrderBy.DESC], ids=["asc", "desc"])
    async def test_list_users_sorted_by_status_follows_enum_declaration_order(
        self, test_db_session: AsyncSession, order: OrderBy
    ) -> None:
        declared_statuses = list(UserStatus)
        statuses_in_creation_order = sorted(
            (UserStatus.ACTIVE, UserStatus.INACTIVE, UserStatus.PENDING_ACTIVATION),
            key=declared_statuses.index,
            reverse=True,
        )

        users_created = [
            await make_user(test_db_session, role=UserRole.TEACHER, status=status)
            for status in statuses_in_creation_order
        ]

        expected_users = sorted(
            users_created,
            key=lambda user: declared_statuses.index(user.status),
            reverse=order == OrderBy.DESC,
        )

        users, _ = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersDirector(),
            sort_by=UserSortField.STATUS,
            order=order,
        )

        assert [user.id for user in users] == [user.id for user in expected_users]

    @pytest.mark.parametrize("order", [OrderBy.ASC, OrderBy.DESC], ids=["asc", "desc"])
    async def test_list_users_with_equal_sort_values_orders_by_id(
        self, test_db_session: AsyncSession, order: OrderBy
    ) -> None:
        users_created = [
            await make_user(test_db_session, role=UserRole.TEACHER, first_name="Aziza")
            for _ in range(3)
        ]
        ids_in_creation_order = [user.id for user in users_created]

        users, _ = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersDirector(),
            sort_by=UserSortField.FIRST_NAME,
            order=order,
        )

        expected_ids = (
            ids_in_creation_order
            if order == OrderBy.ASC
            else list(reversed(ids_in_creation_order))
        )

        assert [user.id for user in users] == expected_ids


class TestRolesScope:
    async def test_list_users_excludes_system_admin(
        self, test_db_session: AsyncSession
    ) -> None:
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        system_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersDirector()
        )

        user_ids = {user.id for user in users}

        assert user_ids == {director.id, teacher.id}
        assert system_admin.id not in user_ids
        assert total == 2

    async def test_list_users_with_excluded_roles_omits_those_roles(
        self, test_db_session: AsyncSession
    ) -> None:
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        student = await make_user(test_db_session, role=UserRole.STUDENT)

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersDirector(),
            excluded_roles=frozenset({UserRole.STUDENT}),
        )

        user_ids = {user.id for user in users}

        assert user_ids == {director.id, teacher.id}
        assert student.id not in user_ids
        assert total == 2

    async def test_list_users_with_allowed_roles_returns_only_those_roles(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        await make_user(test_db_session, role=UserRole.TEACHER)
        student_one = await make_user(test_db_session, role=UserRole.STUDENT)
        student_two = await make_user(test_db_session, role=UserRole.STUDENT)

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersDirector(),
            allowed_roles=frozenset({UserRole.STUDENT}),
        )

        assert {user.id for user in users} == {student_one.id, student_two.id}
        assert total == 2


class TestPagination:
    async def test_list_users_with_skip_and_limit_returns_requested_page(
        self, test_db_session: AsyncSession
    ) -> None:
        users_created = [
            await make_user(
                test_db_session, role=UserRole.TEACHER, created_at=_created_at(day)
            )
            for day in range(3)
        ]

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersDirector(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.ASC,
            skip=1,
            limit=1,
        )

        assert [user.id for user in users] == [users_created[1].id]
        assert total == 3

    async def test_list_users_with_skip_past_total_returns_empty_items_and_total(
        self, test_db_session: AsyncSession
    ) -> None:
        for _ in range(3):
            await make_user(test_db_session, role=UserRole.TEACHER)

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersDirector(), skip=5, limit=2
        )

        assert users == []
        assert total == 3
