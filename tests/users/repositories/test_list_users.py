from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.schemas.system_admin import UserFiltersAdmin
from school_management_system_lite.users.utils.enums import (
    UserRole,
    UserSortField,
    UserStatus,
)
from tests.factories import make_user

BASE_CREATED_AT = datetime(2024, 1, 1, tzinfo=UTC)


class TestFilters:
    async def test_list_users_with_empty_filters_returns_all_non_admin_users(
        self, test_db_session: AsyncSession
    ) -> None:
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        student = await make_user(test_db_session, role=UserRole.STUDENT)

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersAdmin()
        )

        assert total == 3
        assert {user.id for user in users} == {director.id, teacher.id, student.id}

    @pytest.mark.parametrize(
        ("filter_field", "matching_values", "non_matching_value", "filter_value"),
        [
            pytest.param(
                "first_name",
                ("Umarali", "Umar"),
                "Shavkat",
                "umar",
                id="first_name_prefix",
            ),
            pytest.param(
                "first_name",
                ("Umarali", "Shirali"),
                "Shavkat",
                "rali",
                id="first_name_middle",
            ),
            pytest.param(
                "last_name", ("Mirzoev", "Mirzoev"), "Misokov", "mirzo", id="last_name"
            ),
            pytest.param(
                "phone_number",
                ("+992111111111", "+992111111222"),
                "+992222222222",
                "111",
                id="phone_number",
            ),
            pytest.param(
                "email",
                ("umarali@gmail.com", "umar@gmail.com"),
                "shavkat@gmail.com",
                "umar",
                id="email",
            ),
        ],
    )
    async def test_list_users_with_filter_returns_only_matching_users(
        self,
        test_db_session: AsyncSession,
        filter_field: str,
        matching_values: tuple[str, str],
        non_matching_value: str,
        filter_value: str,
    ) -> None:
        director_fields: dict[str, Any] = {filter_field: matching_values[0]}
        teacher_one_fields: dict[str, Any] = {filter_field: matching_values[1]}
        teacher_two_fields: dict[str, Any] = {filter_field: non_matching_value}

        director = await make_user(
            test_db_session, role=UserRole.DIRECTOR, **director_fields
        )
        teacher_one = await make_user(
            test_db_session, role=UserRole.TEACHER, **teacher_one_fields
        )
        teacher_two = await make_user(
            test_db_session, role=UserRole.TEACHER, **teacher_two_fields
        )

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersAdmin(**{filter_field: filter_value})
        )

        ids = {user.id for user in users}

        assert total == 2
        assert ids == {director.id, teacher_one.id}
        assert teacher_two.id not in ids

    async def test_list_users_with_multiple_filters_returns_users_matching_all(
        self, test_db_session: AsyncSession
    ) -> None:
        matching_user = await make_user(
            test_db_session,
            role=UserRole.DIRECTOR,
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
            filters=UserFiltersAdmin(first_name="umar", last_name="mirzo"),
        )

        assert total == 1
        assert [user.id for user in users] == [matching_user.id]

    async def test_list_users_with_unmatched_filter_returns_empty_page(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.TEACHER, first_name="Shavkat")

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersAdmin(first_name="umar")
        )

        assert list(users) == []
        assert total == 0

    @pytest.mark.parametrize(
        ("filter_value", "literal_match_name", "other_name"),
        [
            pytest.param("a_c", "Xa_cx", "Xabcx", id="underscore"),
            pytest.param("a%c", "Xa%cx", "Xabcx", id="percent"),
            pytest.param("a/c", "Xa/cx", "Xabcx", id="slash"),
        ],
    )
    async def test_list_users_with_wildcard_filter_matches_characters_literally(
        self,
        test_db_session: AsyncSession,
        filter_value: str,
        literal_match_name: str,
        other_name: str,
    ) -> None:
        literal_match = await make_user(
            test_db_session, role=UserRole.DIRECTOR, first_name=literal_match_name
        )
        await make_user(test_db_session, role=UserRole.TEACHER, first_name=other_name)

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersAdmin(first_name=filter_value)
        )

        assert total == 1
        assert [user.id for user in users] == [literal_match.id]


class TestSorting:
    @pytest.mark.parametrize("order", [OrderBy.ASC, OrderBy.DESC], ids=["asc", "desc"])
    @pytest.mark.parametrize(
        ("sort_by", "field_name", "values", "ascending_indexes"),
        [
            pytest.param(
                UserSortField.CREATED_AT,
                "created_at",
                [
                    BASE_CREATED_AT + timedelta(days=2),
                    BASE_CREATED_AT,
                    BASE_CREATED_AT + timedelta(days=1),
                ],
                (1, 2, 0),
                id="created_at",
            ),
            pytest.param(
                UserSortField.FIRST_NAME,
                "first_name",
                ["Shavkat", "Behruz", "Aziz"],
                (2, 1, 0),
                id="first_name",
            ),
            pytest.param(
                UserSortField.LAST_NAME,
                "last_name",
                ["Mirzoev", "Aliev", "Idrisov"],
                (1, 2, 0),
                id="last_name",
            ),
            pytest.param(
                UserSortField.STATUS,
                "status",
                [
                    UserStatus.WITHDRAWN,
                    UserStatus.ACTIVE,
                    UserStatus.PENDING_ACTIVATION,
                    UserStatus.GRADUATED,
                    UserStatus.INACTIVE,
                    UserStatus.EXPELLED,
                ],
                (1, 5, 3, 4, 2, 0),
                id="status",
            ),
        ],
    )
    async def test_list_users_sorted_by_field_returns_requested_order(
        self,
        test_db_session: AsyncSession,
        sort_by: UserSortField,
        field_name: str,
        values: list[Any],
        ascending_indexes: tuple[int, ...],
        order: OrderBy,
    ) -> None:
        users = [
            await make_user(
                test_db_session, role=UserRole.TEACHER, **{field_name: value}
            )
            for value in values
        ]
        expected_users = [users[index] for index in ascending_indexes]

        if order == OrderBy.DESC:
            expected_users.reverse()

        result, _ = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersAdmin(),
            sort_by=sort_by,
            order=order,
        )

        assert [user.id for user in result] == [user.id for user in expected_users]

    @pytest.mark.parametrize("order", [OrderBy.ASC, OrderBy.DESC], ids=["asc", "desc"])
    async def test_list_users_with_equal_sort_values_orders_by_id_in_same_direction(
        self, test_db_session: AsyncSession, order: OrderBy
    ) -> None:
        users = [
            await make_user(test_db_session, role=UserRole.TEACHER, first_name="Aziz")
            for _ in range(3)
        ]
        expected_ids = [user.id for user in users]

        if order == OrderBy.DESC:
            expected_ids.reverse()

        result, _ = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersAdmin(),
            sort_by=UserSortField.FIRST_NAME,
            order=order,
        )

        assert [user.id for user in result] == expected_ids


class TestRolesScope:
    async def test_list_users_always_excludes_system_admins(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        await make_user(test_db_session, role=UserRole.TEACHER)
        system_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersAdmin()
        )

        assert system_admin.id not in {user.id for user in users}
        assert total == 2

    async def test_list_users_with_excluded_roles_omits_those_roles(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        await make_user(test_db_session, role=UserRole.TEACHER)
        student = await make_user(test_db_session, role=UserRole.STUDENT)

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersAdmin(),
            excluded_roles=frozenset({UserRole.STUDENT}),
        )

        assert student.id not in {user.id for user in users}
        assert total == 2

    async def test_list_users_with_allowed_roles_returns_only_those_roles(
        self, test_db_session: AsyncSession
    ) -> None:
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        student_one = await make_user(test_db_session, role=UserRole.STUDENT)
        student_two = await make_user(test_db_session, role=UserRole.STUDENT)

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersAdmin(),
            allowed_roles=frozenset({UserRole.STUDENT}),
        )

        ids = {user.id for user in users}

        assert ids == {student_one.id, student_two.id}
        assert director.id not in ids
        assert teacher.id not in ids
        assert total == 2

    async def test_list_users_with_empty_allowed_roles_returns_empty_page(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        await make_user(test_db_session, role=UserRole.TEACHER)

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersAdmin(), allowed_roles=frozenset()
        )

        assert list(users) == []
        assert total == 0

    async def test_list_users_with_empty_excluded_roles_excludes_no_one(
        self, test_db_session: AsyncSession
    ) -> None:
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersAdmin(), excluded_roles=frozenset()
        )

        assert {user.id for user in users} == {director.id, teacher.id}
        assert total == 2


class TestPagination:
    async def test_list_users_with_skip_and_limit_returns_requested_slice(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.DIRECTOR, first_name="Aziz")
        middle_user = await make_user(
            test_db_session, role=UserRole.TEACHER, first_name="Behruz"
        )
        await make_user(test_db_session, role=UserRole.TEACHER, first_name="Shavkat")

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersAdmin(),
            sort_by=UserSortField.FIRST_NAME,
            order=OrderBy.ASC,
            skip=1,
            limit=1,
        )

        assert total == 3
        assert [user.id for user in users] == [middle_user.id]

    async def test_list_users_with_skip_beyond_total_returns_empty_page_with_total(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        await make_user(test_db_session, role=UserRole.TEACHER)

        users, total = await user_base_repository.list_users(
            test_db_session, filters=UserFiltersAdmin(), skip=10, limit=10
        )

        assert list(users) == []
        assert total == 2

    async def test_list_users_with_last_page_smaller_than_limit_returns_remainder(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.DIRECTOR, first_name="Aziz")
        await make_user(test_db_session, role=UserRole.TEACHER, first_name="Behruz")
        last_user = await make_user(
            test_db_session, role=UserRole.TEACHER, first_name="Shavkat"
        )

        users, total = await user_base_repository.list_users(
            test_db_session,
            filters=UserFiltersAdmin(),
            sort_by=UserSortField.FIRST_NAME,
            order=OrderBy.ASC,
            skip=2,
            limit=2,
        )

        assert total == 3
        assert [user.id for user in users] == [last_user.id]
