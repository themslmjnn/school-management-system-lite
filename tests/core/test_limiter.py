from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import FastAPI, Request, Response, status
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from structlog.testing import capture_logs

from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.core.config import get_settings
from school_management_system_lite.core.dependencies.auth import (
    authenticated_user,
    require_system_admin,
)
from school_management_system_lite.core.dependencies.database import get_db_session
from school_management_system_lite.core.exceptions.exceptions import AccessDeniedError
from school_management_system_lite.core.exceptions.handlers import (
    register_exception_handlers,
)
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole
from tests.factories import make_user
from tests.helpers import make_auth_header

DUMMY_LIMIT = "2/minute"
REQUEST_LIMIT = 2

DEFAULT_CLIENT_HOST = "127.0.0.1"
OTHER_CLIENT_HOST = "203.0.113.7"
CLIENT_PORT = 50000

USER_ID = 42

IP_LIMITED_PATH = "/ip-limited"
OTHER_IP_LIMITED_PATH = "/other-ip-limited"
BODY_ERROR_PATH = "/body-error"
VALIDATED_PATH = "/validated"
USER_LIMITED_PATH = "/user-limited"
ADMIN_LIMITED_PATH = "/admin-limited"

RATE_LIMIT_HEADERS = (
    "X-RateLimit-Limit",
    "X-RateLimit-Remaining",
    "X-RateLimit-Reset",
)

RATE_LIMIT_EXCEEDED_BODY = {
    "error_code": "RATE_LIMIT_EXCEEDED",
    "detail": "Too many requests",
}

NON_ADMIN_ROLES = [UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT]
NON_ADMIN_ROLE_IDS = [role.name.lower() for role in NON_ADMIN_ROLES]


def _build_rate_limit_app() -> FastAPI:
    rate_limit_app = FastAPI()

    rate_limit_app.state.settings = get_settings()
    rate_limit_app.state.limiter = limiter

    register_exception_handlers(rate_limit_app)

    @rate_limit_app.get(IP_LIMITED_PATH)
    @limiter.limit(DUMMY_LIMIT)
    async def ip_limited_endpoint(
        request: Request, response: Response
    ) -> dict[str, bool]:
        return {"ok": True}

    @rate_limit_app.get(OTHER_IP_LIMITED_PATH)
    @limiter.limit(DUMMY_LIMIT)
    async def other_ip_limited_endpoint(
        request: Request, response: Response
    ) -> dict[str, bool]:
        return {"ok": True}

    @rate_limit_app.get(BODY_ERROR_PATH)
    @limiter.limit(DUMMY_LIMIT)
    async def body_error_endpoint(
        request: Request, response: Response
    ) -> dict[str, bool]:
        raise auth_exceptions.InvalidAccessTokenError()

    @rate_limit_app.get(VALIDATED_PATH)
    @limiter.limit(DUMMY_LIMIT)
    async def validated_endpoint(
        request: Request, response: Response, required_value: int
    ) -> dict[str, bool]:
        return {"ok": True}

    @rate_limit_app.get(USER_LIMITED_PATH)
    @limiter.limit(DUMMY_LIMIT, key_func=get_user_identifier)
    async def user_limited_endpoint(
        request: Request,
        response: Response,
        current_user: authenticated_user,
    ) -> dict[str, bool]:
        return {"ok": True}

    @rate_limit_app.get(ADMIN_LIMITED_PATH)
    @limiter.limit(DUMMY_LIMIT, key_func=get_user_identifier)
    async def admin_limited_endpoint(
        request: Request,
        response: Response,
        current_user: require_system_admin,
    ) -> dict[str, bool]:
        return {"ok": True}

    return rate_limit_app


RATE_LIMIT_APP = _build_rate_limit_app()


@asynccontextmanager
async def _build_client(
    *,
    client_host: str = DEFAULT_CLIENT_HOST,
    db_session: AsyncSession | None = None,
) -> AsyncIterator[AsyncClient]:
    async def override_get_db_session() -> AsyncIterator[AsyncSession]:
        assert db_session is not None

        yield db_session

    if db_session is not None:
        RATE_LIMIT_APP.dependency_overrides[get_db_session] = override_get_db_session

    try:
        async with AsyncClient(
            transport=ASGITransport(
                app=RATE_LIMIT_APP,
                client=(client_host, CLIENT_PORT),
            ),
            base_url="http://test",
        ) as client:
            yield client

    finally:
        RATE_LIMIT_APP.dependency_overrides.pop(get_db_session, None)


async def _send_requests(
    client: AsyncClient,
    path: str,
    count: int,
    *,
    headers: dict[str, str] | None = None,
    params: dict[str, int] | None = None,
) -> list[httpx.Response]:
    responses: list[httpx.Response] = []

    for _ in range(count):
        responses.append(await client.get(path, headers=headers, params=params))

    return responses


def _build_request(*, client_host: str = DEFAULT_CLIENT_HOST) -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [],
            "client": (client_host, CLIENT_PORT),
        }
    )


class TestGetUserIdentifier:
    def test_get_user_identifier_with_user_id_returns_user_key(self) -> None:
        request = _build_request()
        request.state.user_id = USER_ID

        identifier = get_user_identifier(request)

        assert identifier == f"user:{USER_ID}"

    def test_get_user_identifier_without_user_id_returns_client_ip(self) -> None:
        request = _build_request(client_host=OTHER_CLIENT_HOST)

        identifier = get_user_identifier(request)

        assert identifier == OTHER_CLIENT_HOST

    def test_get_user_identifier_with_none_user_id_returns_client_ip(self) -> None:
        request = _build_request(client_host=OTHER_CLIENT_HOST)
        request.state.user_id = None

        identifier = get_user_identifier(request)

        assert identifier == OTHER_CLIENT_HOST


@pytest.mark.usefixtures("limiter_on")
class TestIpEndpointSuccess:
    async def test_request_within_limit_returns_ok_with_rate_limit_headers(
        self,
    ) -> None:
        async with _build_client() as client:
            first_response, second_response = await _send_requests(
                client, IP_LIMITED_PATH, REQUEST_LIMIT
            )

        assert first_response.status_code == status.HTTP_200_OK
        assert first_response.json() == {"ok": True}
        assert first_response.headers["X-RateLimit-Limit"] == str(REQUEST_LIMIT)
        assert first_response.headers["X-RateLimit-Remaining"] == str(REQUEST_LIMIT - 1)
        assert "X-RateLimit-Reset" in first_response.headers

        assert second_response.status_code == status.HTTP_200_OK
        assert second_response.headers["X-RateLimit-Remaining"] == "0"


@pytest.mark.usefixtures("limiter_on")
class TestIpEndpointExceeded:
    async def test_request_over_limit_returns_429_with_error_body(self) -> None:
        async with _build_client() as client:
            responses = await _send_requests(client, IP_LIMITED_PATH, REQUEST_LIMIT + 1)

        *allowed_responses, blocked_response = responses

        assert all(
            response.status_code == status.HTTP_200_OK for response in allowed_responses
        )
        assert blocked_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert blocked_response.json() == RATE_LIMIT_EXCEEDED_BODY

    async def test_request_over_limit_includes_retry_after_and_rate_limit_headers(
        self,
    ) -> None:
        async with _build_client() as client:
            responses = await _send_requests(client, IP_LIMITED_PATH, REQUEST_LIMIT + 1)

        blocked_response = responses[-1]
        retry_after_seconds = int(blocked_response.headers["Retry-After"])

        assert blocked_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert 0 < retry_after_seconds <= 60
        assert blocked_response.headers["X-RateLimit-Limit"] == str(REQUEST_LIMIT)
        assert blocked_response.headers["X-RateLimit-Remaining"] == "0"
        assert "X-RateLimit-Reset" in blocked_response.headers

    async def test_request_over_limit_logs_rate_limit_warning(self) -> None:
        async with _build_client() as client:
            with capture_logs() as captured_logs:
                await _send_requests(client, IP_LIMITED_PATH, REQUEST_LIMIT + 1)

        rate_limit_logs = [
            entry for entry in captured_logs if entry["event"] == "rate_limit_exceeded"
        ]

        assert len(rate_limit_logs) == 1
        assert rate_limit_logs[0]["log_level"] == "warning"
        assert rate_limit_logs[0]["method"] == "GET"
        assert rate_limit_logs[0]["path"] == IP_LIMITED_PATH


@pytest.mark.usefixtures("limiter_on")
class TestIpEndpointKeying:
    async def test_request_from_different_ip_has_independent_counter(self) -> None:
        async with _build_client() as first_client:
            first_ip_responses = await _send_requests(
                first_client, IP_LIMITED_PATH, REQUEST_LIMIT + 1
            )

        async with _build_client(client_host=OTHER_CLIENT_HOST) as second_client:
            second_ip_response = await second_client.get(IP_LIMITED_PATH)

        assert first_ip_responses[-1].status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert second_ip_response.status_code == status.HTTP_200_OK
        assert second_ip_response.headers["X-RateLimit-Remaining"] == str(
            REQUEST_LIMIT - 1
        )

    async def test_request_to_other_endpoint_has_independent_counter(self) -> None:
        async with _build_client() as client:
            first_endpoint_responses = await _send_requests(
                client, IP_LIMITED_PATH, REQUEST_LIMIT + 1
            )
            other_endpoint_response = await client.get(OTHER_IP_LIMITED_PATH)

        assert (
            first_endpoint_responses[-1].status_code
            == status.HTTP_429_TOO_MANY_REQUESTS
        )
        assert other_endpoint_response.status_code == status.HTTP_200_OK
        assert other_endpoint_response.headers["X-RateLimit-Remaining"] == str(
            REQUEST_LIMIT - 1
        )


@pytest.mark.usefixtures("limiter_on")
class TestIpEndpointCounting:
    async def test_request_failing_inside_endpoint_is_counted(self) -> None:
        async with _build_client() as client:
            responses = await _send_requests(client, BODY_ERROR_PATH, REQUEST_LIMIT + 1)

        *failed_responses, blocked_response = responses

        for failed_response in failed_responses:
            assert failed_response.status_code == status.HTTP_401_UNAUTHORIZED
            assert (
                failed_response.json()["error_code"]
                == auth_exceptions.InvalidAccessTokenError.error_code
            )

        assert blocked_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert blocked_response.json() == RATE_LIMIT_EXCEEDED_BODY

    async def test_request_failing_validation_is_not_counted(self) -> None:
        async with _build_client() as client:
            invalid_responses = await _send_requests(
                client, VALIDATED_PATH, REQUEST_LIMIT + 1
            )
            valid_response = await client.get(
                VALIDATED_PATH, params={"required_value": 1}
            )

        for invalid_response in invalid_responses:
            assert invalid_response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
            assert invalid_response.json()["error_code"] == "VALIDATION_ERROR"

        assert valid_response.status_code == status.HTTP_200_OK
        assert valid_response.headers["X-RateLimit-Remaining"] == str(REQUEST_LIMIT - 1)


@pytest.mark.usefixtures("limiter_on")
class TestUserEndpointSuccess:
    async def test_authenticated_request_within_limit_returns_ok_with_headers(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        auth_header = await make_auth_header(test_db_session, teacher)

        async with _build_client(db_session=test_db_session) as client:
            response = await client.get(USER_LIMITED_PATH, headers=auth_header)

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {"ok": True}
        assert response.headers["X-RateLimit-Limit"] == str(REQUEST_LIMIT)
        assert response.headers["X-RateLimit-Remaining"] == str(REQUEST_LIMIT - 1)
        assert "X-RateLimit-Reset" in response.headers


@pytest.mark.usefixtures("limiter_on")
class TestUserEndpointAuth:
    async def test_request_without_token_returns_401_and_is_not_counted(
        self, test_db_session: AsyncSession
    ) -> None:
        async with _build_client(db_session=test_db_session) as client:
            responses = await _send_requests(
                client, USER_LIMITED_PATH, REQUEST_LIMIT + 1
            )

        for response in responses:
            assert response.status_code == status.HTTP_401_UNAUTHORIZED
            assert (
                response.json()["error_code"]
                == auth_exceptions.InvalidAccessTokenError.error_code
            )

    @pytest.mark.parametrize("role", NON_ADMIN_ROLES, ids=NON_ADMIN_ROLE_IDS)
    async def test_request_with_non_admin_role_returns_403_and_is_not_counted(
        self, test_db_session: AsyncSession, role: UserRole
    ) -> None:
        non_admin_user = await make_user(test_db_session, role=role)
        auth_header = await make_auth_header(test_db_session, non_admin_user)

        async with _build_client(db_session=test_db_session) as client:
            responses = await _send_requests(
                client, ADMIN_LIMITED_PATH, REQUEST_LIMIT + 1, headers=auth_header
            )

        for response in responses:
            assert response.status_code == status.HTTP_403_FORBIDDEN
            assert response.json()["error_code"] == AccessDeniedError.error_code


@pytest.mark.usefixtures("limiter_on")
class TestUserEndpointExceeded:
    async def test_authenticated_request_over_limit_returns_429(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        auth_header = await make_auth_header(test_db_session, teacher)

        async with _build_client(db_session=test_db_session) as client:
            responses = await _send_requests(
                client, USER_LIMITED_PATH, REQUEST_LIMIT + 1, headers=auth_header
            )

        *allowed_responses, blocked_response = responses

        assert all(
            response.status_code == status.HTTP_200_OK for response in allowed_responses
        )
        assert blocked_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert blocked_response.json() == RATE_LIMIT_EXCEEDED_BODY


@pytest.mark.usefixtures("limiter_on")
class TestUserEndpointKeying:
    async def test_requests_from_two_users_on_same_ip_have_independent_counters(
        self, test_db_session: AsyncSession, teacher: User, student: User
    ) -> None:
        teacher_header = await make_auth_header(test_db_session, teacher)
        student_header = await make_auth_header(test_db_session, student)

        async with _build_client(db_session=test_db_session) as client:
            teacher_responses = await _send_requests(
                client, USER_LIMITED_PATH, REQUEST_LIMIT + 1, headers=teacher_header
            )
            student_response = await client.get(
                USER_LIMITED_PATH, headers=student_header
            )

        assert teacher_responses[-1].status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert student_response.status_code == status.HTTP_200_OK
        assert student_response.headers["X-RateLimit-Remaining"] == str(
            REQUEST_LIMIT - 1
        )

    async def test_requests_from_same_user_on_two_ips_share_one_counter(
        self, test_db_session: AsyncSession, teacher: User
    ) -> None:
        auth_header = await make_auth_header(test_db_session, teacher)

        async with (
            _build_client(db_session=test_db_session) as first_ip_client,
            _build_client(
                client_host=OTHER_CLIENT_HOST, db_session=test_db_session
            ) as second_ip_client,
        ):
            first_response = await first_ip_client.get(
                USER_LIMITED_PATH, headers=auth_header
            )
            second_response = await second_ip_client.get(
                USER_LIMITED_PATH, headers=auth_header
            )
            blocked_response = await first_ip_client.get(
                USER_LIMITED_PATH, headers=auth_header
            )

        assert first_response.status_code == status.HTTP_200_OK
        assert second_response.status_code == status.HTTP_200_OK
        assert blocked_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert blocked_response.json() == RATE_LIMIT_EXCEEDED_BODY
