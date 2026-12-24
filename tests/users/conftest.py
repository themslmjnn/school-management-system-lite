from unittest.mock import AsyncMock

import pytest
from pytest_mock import MockerFixture


@pytest.fixture
def mock_send_admin_identity_override_email(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.system_admin.send_admin_identity_override_email",
        new_callable=AsyncMock,
    )


@pytest.fixture
def mock_send_admin_account_reactivation_email(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.system_admin.send_admin_account_reactivation_email",
        new_callable=AsyncMock,
    )


@pytest.fixture
def mock_send_email_changed_notification(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.authenticated.send_email_changed_notification",
        new_callable=AsyncMock,
    )


# USERS MODULE - SYSTEM ADMIN
@pytest.fixture
def mock_users_get_cache_admin(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.system_admin.get_cache",
        new_callable=AsyncMock,
        return_value=None,
    )


@pytest.fixture
def mock_users_delete_cache_admin(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.system_admin.delete_cache",
        new_callable=AsyncMock,
    )


@pytest.fixture
def mock_users_set_cache_admin(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.system_admin.set_cache",
        new_callable=AsyncMock,
    )


@pytest.fixture
def mock_user_repository_get_by_id_admin(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.system_admin.user_repository.get_by_id",
        new_callable=AsyncMock,
    )


@pytest.fixture
def mock_user_repository_get_by_id_shared(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.authenticated.user_repository.get_by_id",
        new_callable=AsyncMock,
    )


@pytest.fixture
def mock_users_get_cache_shared(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.authenticated.get_cache",
        new_callable=AsyncMock,
        return_value=None,
    )


@pytest.fixture
def mock_users_set_cache_shared(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.authenticated.set_cache",
        new_callable=AsyncMock,
    )


@pytest.fixture
def mock_users_delete_cache_shared(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.users.services.authenticated.delete_cache",
        new_callable=AsyncMock,
    )
