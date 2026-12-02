from unittest.mock import AsyncMock

import pytest
from pytest_mock import MockerFixture


@pytest.fixture
def mock_send_password_changed_notification(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(
        "school_management_system_lite.auth.services.shared.send_password_changed_notification",
        new_callable=AsyncMock,
    )
