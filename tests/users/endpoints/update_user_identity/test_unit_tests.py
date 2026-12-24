import itertools
from typing import Protocol
from unittest.mock import AsyncMock

import pytest
from pytest_mock import MockerFixture
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.redis.cache_keys import UserCacheKeys
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.schemas import system_admin as user_schemas
from school_management_system_lite.users.services import system_admin as user_service
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user

UNKNOWN_USER_ID = 999999

UPDATED_FIRST_NAME = "Updated-Firstname"

IDENTITY_FIELDS = (
    "first_name",
    "last_name",
    "middle_name",
    "address",
    "phone_number",
)

UNTOUCHED_FIELDS = (
    "last_name",
    "middle_name",
    "address",
    "email",
    "role",
    "status",
    "date_of_birth",
    "password_hash",
)

NO_NEW_VALUE_SENT_FIELDS = [
    pytest.param((), id="empty_payload"),
    pytest.param(IDENTITY_FIELDS, id="current_values"),
]

UPDATABLE_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)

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


class UpdateIdentity(Protocol):
    async def __call__(
        self,
        user_id: int,
        payload: user_schemas.UpdateUserIdentityAdmin,
        redis_client: Redis | None = None,
    ) -> None: ...


def _user_cache_keys(user_id: int) -> tuple[str, ...]:
    return (
        UserCacheKeys.student_detailed_response_key_admin(user_id),
        UserCacheKeys.staff_detailed_response_key_admin(user_id),
        UserCacheKeys.detailed_response_key_self(user_id),
    )


@pytest.fixture
def update_identity(
    test_db_session: AsyncSession,
    system_admin: User,
    mock_send_admin_identity_override_email: AsyncMock,
) -> UpdateIdentity:
    async def _update_identity(
        user_id: int,
        payload: user_schemas.UpdateUserIdentityAdmin,
        redis_client: Redis | None = None,
    ) -> None:
        await user_service.update_user_identity(
            test_db_session,
            redis_client,
            actor_id=system_admin.id,
            target_user_id=user_id,
            payload=payload,
        )

    return _update_identity


async def _seed_cache(redis_client: Redis, cache_keys: tuple[str, ...]) -> None:
    for cache_key in cache_keys:
        await redis_client.set(cache_key, "cached")


def _payload_from_current_values(
    user: User, sent_fields: tuple[str, ...]
) -> user_schemas.UpdateUserIdentityAdmin:
    return user_schemas.UpdateUserIdentityAdmin(
        **{field: getattr(user, field) for field in sent_fields}
    )


def _make_commit_raise_integrity_error(
    mocker: MockerFixture, session: AsyncSession
) -> IntegrityError:
    integrity_error = IntegrityError("UPDATE users", {}, Exception("other constraint"))

    mocker.patch.object(session, "commit", side_effect=integrity_error)

    return integrity_error


class TestSuccessFlow:
    async def test_update_user_identity_with_some_fields_saves_only_sent_fields(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        teacher: User,
    ) -> None:
        original_values = {field: getattr(teacher, field) for field in UNTOUCHED_FIELDS}

        await update_identity(
            teacher.id,
            user_schemas.UpdateUserIdentityAdmin(
                first_name=UPDATED_FIRST_NAME, phone_number="+992111222333"
            ),
        )

        await test_db_session.refresh(teacher)

        assert teacher.first_name == UPDATED_FIRST_NAME
        assert teacher.phone_number == "+992111222333"

        for field, original_value in original_values.items():
            assert getattr(teacher, field) == original_value

    async def test_update_user_identity_with_all_fields_saves_all_fields(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        teacher: User,
    ) -> None:
        new_values = {
            "first_name": UPDATED_FIRST_NAME,
            "last_name": "Updated-Lastname",
            "middle_name": "Updated-Middlename",
            "address": "Updated user address",
            "phone_number": "+992111222333",
        }

        await update_identity(
            teacher.id, user_schemas.UpdateUserIdentityAdmin(**new_values)
        )

        await test_db_session.refresh(teacher)

        for field, expected_value in new_values.items():
            assert getattr(teacher, field) == expected_value

    async def test_update_user_identity_with_none_optional_fields_clears_them(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        teacher: User,
    ) -> None:
        await update_identity(
            teacher.id,
            user_schemas.UpdateUserIdentityAdmin(middle_name=None, address=None),
        )

        await test_db_session.refresh(teacher)

        assert teacher.middle_name is None
        assert teacher.address is None

    @pytest.mark.parametrize("sent_fields", NO_NEW_VALUE_SENT_FIELDS)
    async def test_update_user_identity_without_new_values_does_not_commit(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        teacher: User,
        mocker: MockerFixture,
        sent_fields: tuple[str, ...],
    ) -> None:
        payload = _payload_from_current_values(teacher, sent_fields)
        commit_spy = mocker.spy(test_db_session, "commit")

        await update_identity(teacher.id, payload)

        commit_spy.assert_not_called()


class TestEmailSending:
    async def test_update_user_identity_with_new_value_sends_email_to_user_once(
        self,
        update_identity: UpdateIdentity,
        teacher: User,
        mock_send_admin_identity_override_email: AsyncMock,
    ) -> None:
        await update_identity(
            teacher.id,
            user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
        )

        mock_send_admin_identity_override_email.assert_called_once_with(teacher.email)

    @pytest.mark.parametrize("sent_fields", NO_NEW_VALUE_SENT_FIELDS)
    async def test_update_user_identity_without_new_values_sends_no_email(
        self,
        update_identity: UpdateIdentity,
        teacher: User,
        mock_send_admin_identity_override_email: AsyncMock,
        sent_fields: tuple[str, ...],
    ) -> None:
        payload = _payload_from_current_values(teacher, sent_fields)

        await update_identity(teacher.id, payload)

        mock_send_admin_identity_override_email.assert_not_called()


class TestCacheHandling:
    async def test_update_user_identity_with_new_value_deletes_all_user_cache_keys(
        self,
        update_identity: UpdateIdentity,
        test_redis_client: Redis,
        teacher: User,
    ) -> None:
        cache_keys = _user_cache_keys(teacher.id)

        await _seed_cache(test_redis_client, cache_keys)

        await update_identity(
            teacher.id,
            user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
            test_redis_client,
        )

        assert await test_redis_client.exists(*cache_keys) == 0

    async def test_update_user_identity_with_new_value_keeps_other_users_cache_keys(
        self,
        update_identity: UpdateIdentity,
        test_redis_client: Redis,
        teacher: User,
        student: User,
    ) -> None:
        other_user_cache_keys = _user_cache_keys(student.id)

        await _seed_cache(test_redis_client, other_user_cache_keys)

        await update_identity(
            teacher.id,
            user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
            test_redis_client,
        )

        assert await test_redis_client.exists(*other_user_cache_keys) == len(
            other_user_cache_keys
        )

    @pytest.mark.parametrize("sent_fields", NO_NEW_VALUE_SENT_FIELDS)
    async def test_update_user_identity_without_new_values_keeps_cache_keys(
        self,
        update_identity: UpdateIdentity,
        test_redis_client: Redis,
        teacher: User,
        sent_fields: tuple[str, ...],
    ) -> None:
        cache_keys = _user_cache_keys(teacher.id)
        payload = _payload_from_current_values(teacher, sent_fields)

        await _seed_cache(test_redis_client, cache_keys)

        await update_identity(teacher.id, payload, test_redis_client)

        assert await test_redis_client.exists(*cache_keys) == len(cache_keys)

    async def test_update_user_identity_without_redis_client_saves_data(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        teacher: User,
    ) -> None:
        await update_identity(
            teacher.id,
            user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
            None,
        )

        await test_db_session.refresh(teacher)

        assert teacher.first_name == UPDATED_FIRST_NAME


class TestDBConstraintsHandling:
    @pytest.mark.parametrize(
        ["phone_owner_role", "target_role"], PHONE_OWNER_AND_TARGET_ROLE_PAIRS
    )
    async def test_update_user_identity_with_taken_phone_raises_phone_taken_error(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        phone_owner_role: UserRole,
        target_role: UserRole,
    ) -> None:
        phone_owner = await make_user(test_db_session, role=phone_owner_role)
        target_user = await make_user(test_db_session, role=target_role)

        await test_db_session.commit()

        original_first_name = target_user.first_name
        original_phone_number = target_user.phone_number
        payload = user_schemas.UpdateUserIdentityAdmin(
            first_name=UPDATED_FIRST_NAME,
            phone_number=phone_owner.phone_number,
        )

        with pytest.raises(user_exceptions.PhoneNumberAlreadyTakenError):
            await update_identity(target_user.id, payload)

        await test_db_session.refresh(target_user)

        assert target_user.first_name == original_first_name
        assert target_user.phone_number == original_phone_number

    async def test_update_user_identity_with_taken_phone_leaves_cache_and_email_untouched(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        test_redis_client: Redis,
        mock_send_admin_identity_override_email: AsyncMock,
        teacher: User,
        student: User,
    ) -> None:
        await test_db_session.commit()

        cache_keys = _user_cache_keys(teacher.id)
        payload = user_schemas.UpdateUserIdentityAdmin(
            first_name=UPDATED_FIRST_NAME,
            phone_number=student.phone_number,
        )

        await _seed_cache(test_redis_client, cache_keys)

        with pytest.raises(user_exceptions.PhoneNumberAlreadyTakenError):
            await update_identity(teacher.id, payload, test_redis_client)

        assert await test_redis_client.exists(*cache_keys) == len(cache_keys)

        mock_send_admin_identity_override_email.assert_not_called()


class TestUnexpectedFailureHandling:
    async def test_update_user_identity_with_other_integrity_error_rolls_back_and_reraises(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        teacher: User,
        mocker: MockerFixture,
    ) -> None:
        await test_db_session.commit()

        integrity_error = _make_commit_raise_integrity_error(mocker, test_db_session)
        rollback_spy = mocker.spy(test_db_session, "rollback")

        with pytest.raises(IntegrityError) as raised_error:
            await update_identity(
                teacher.id,
                user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
            )

        assert raised_error.value is integrity_error

        rollback_spy.assert_called_once()

    async def test_update_user_identity_with_other_integrity_error_leaves_cache_and_email_untouched(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        test_redis_client: Redis,
        mock_send_admin_identity_override_email: AsyncMock,
        teacher: User,
        mocker: MockerFixture,
    ) -> None:
        await test_db_session.commit()

        cache_keys = _user_cache_keys(teacher.id)

        await _seed_cache(test_redis_client, cache_keys)

        _make_commit_raise_integrity_error(mocker, test_db_session)

        with pytest.raises(IntegrityError):
            await update_identity(
                teacher.id,
                user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
                test_redis_client,
            )

        assert await test_redis_client.exists(*cache_keys) == len(cache_keys)

        mock_send_admin_identity_override_email.assert_not_called()


class TestUpdatableRoles:
    @pytest.mark.parametrize(
        "target_role",
        UPDATABLE_ROLES,
        ids=lambda target_role: target_role.name.lower(),
    )
    async def test_update_user_identity_of_updatable_role_saves_data(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        target_role: UserRole,
    ) -> None:
        target_user = await make_user(test_db_session, role=target_role)

        await update_identity(
            target_user.id,
            user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
        )

        await test_db_session.refresh(target_user)

        assert target_user.first_name == UPDATED_FIRST_NAME

    @pytest.mark.parametrize(
        "target_status",
        list(UserStatus),
        ids=lambda target_status: target_status.name.lower(),
    )
    async def test_update_user_identity_of_user_in_any_status_saves_data(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
        target_status: UserStatus,
    ) -> None:
        target_user = await make_user(test_db_session, status=target_status)

        await update_identity(
            target_user.id,
            user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
        )

        await test_db_session.refresh(target_user)

        assert target_user.first_name == UPDATED_FIRST_NAME

    async def test_update_user_identity_of_unknown_user_raises_user_not_found_error(
        self, update_identity: UpdateIdentity
    ) -> None:
        with pytest.raises(user_exceptions.UserNotFoundError):
            await update_identity(
                UNKNOWN_USER_ID,
                user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
            )

    async def test_update_user_identity_of_system_admin_raises_user_not_found_error(
        self,
        test_db_session: AsyncSession,
        update_identity: UpdateIdentity,
    ) -> None:
        other_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        original_first_name = other_admin.first_name

        with pytest.raises(user_exceptions.UserNotFoundError):
            await update_identity(
                other_admin.id,
                user_schemas.UpdateUserIdentityAdmin(first_name=UPDATED_FIRST_NAME),
            )

        await test_db_session.refresh(other_admin)

        assert other_admin.first_name == original_first_name
