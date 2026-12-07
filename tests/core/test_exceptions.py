from functools import lru_cache

import pytest
from fastapi import FastAPI, Request, Response, status
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel, Field, field_validator
from structlog.testing import capture_logs

from school_management_system_lite.core.exceptions.exceptions import AppException
from school_management_system_lite.core.exceptions.handlers import (
    register_exception_handlers,
)
from school_management_system_lite.core.limiter import limiter

CUSTOM_DETAIL = "No conflict with id 5"
SECRET_MESSAGE = "super-secret-internal-value"
RATE_LIMIT = "1/minute"

SERVER_ERROR_STATUS_CODES = [
    status.HTTP_500_INTERNAL_SERVER_ERROR,
    status.HTTP_503_SERVICE_UNAVAILABLE,
]
CLIENT_ERROR_STATUS_CODES = [
    status.HTTP_400_BAD_REQUEST,
    status.HTTP_404_NOT_FOUND,
    status.HTTP_409_CONFLICT,
]
FRAMEWORK_ERROR_REQUESTS = [
    ("GET", "/does-not-exist"),
    ("POST", "/only-get"),
]

VALID_BODY = {
    "name": "Alice",
    "even_number": 2,
    "address": {"zip_code": "12345"},
}


class _ConflictError(AppException):
    status_code = status.HTTP_409_CONFLICT
    error_code = "TEST_CONFLICT"
    detail = "Conflict"


class _UnauthorizedError(AppException):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "TEST_UNAUTHORIZED"
    detail = "Not authenticated"
    headers = {"WWW-Authenticate": "Bearer"}


class _Address(BaseModel):
    zip_code: str


class _ValidationBody(BaseModel):
    name: str = Field(min_length=3)
    even_number: int
    address: _Address

    @field_validator("even_number")
    @classmethod
    def _check_even(cls, value: int) -> int:
        if value % 2 != 0:
            raise ValueError("must be even")

        return value


@lru_cache
def _build_app() -> FastAPI:
    app = FastAPI()
    app.state.limiter = limiter

    register_exception_handlers(app)

    @app.get("/conflict")
    async def raise_conflict() -> None:
        raise _ConflictError()

    @app.get("/conflict-custom-detail")
    async def raise_conflict_with_detail() -> None:
        raise _ConflictError(CUSTOM_DETAIL)

    @app.get("/unauthorized")
    async def raise_unauthorized() -> None:
        raise _UnauthorizedError()

    @app.get("/app-error/{status_code}")
    async def raise_with_status(status_code: int) -> None:
        error = _ConflictError()
        error.status_code = status_code

        raise error

    @app.get("/only-get")
    async def only_get() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/validate")
    async def validate(body: _ValidationBody) -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/limited")
    @limiter.limit(RATE_LIMIT)
    async def limited(request: Request, response: Response) -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError(SECRET_MESSAGE)

    return app


def _build_client() -> AsyncClient:
    return AsyncClient(
        transport=ASGITransport(app=_build_app(), raise_app_exceptions=False),
        base_url="http://test",
    )


class TestAppException:
    def test_init_without_arguments_uses_class_defaults(self) -> None:
        error = AppException()

        assert error.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert error.error_code == "INTERNAL_SERVER_ERROR"
        assert error.detail == "Internal server error"
        assert error.headers is None
        assert str(error) == "Internal server error"

    def test_init_with_detail_overrides_detail_for_instance_only(self) -> None:
        error = _ConflictError(CUSTOM_DETAIL)

        assert error.detail == CUSTOM_DETAIL
        assert error.args == (CUSTOM_DETAIL,)
        assert _ConflictError.detail == "Conflict"

    def test_init_with_headers_overrides_class_headers_for_instance_only(
        self,
    ) -> None:
        custom_headers = {"X-Test": "1"}

        error = _UnauthorizedError(headers=custom_headers)

        assert error.headers == custom_headers
        assert _UnauthorizedError.headers == {"WWW-Authenticate": "Bearer"}

    def test_init_without_headers_keeps_class_headers(self) -> None:
        error = _UnauthorizedError()

        assert error.headers == {"WWW-Authenticate": "Bearer"}

    def test_init_with_positional_headers_raises_type_error(self) -> None:
        with pytest.raises(TypeError):
            AppException("detail", {"X-Test": "1"})  # type: ignore[misc]


class TestAppExceptionHandler:
    async def test_raise_custom_exception_returns_status_error_code_and_detail(
        self,
    ) -> None:
        async with _build_client() as client:
            response = await client.get("/conflict")

        assert response.status_code == _ConflictError.status_code
        assert response.json() == {
            "error_code": _ConflictError.error_code,
            "detail": _ConflictError.detail,
        }

    async def test_raise_exception_with_detail_returns_custom_detail(self) -> None:
        async with _build_client() as client:
            response = await client.get("/conflict-custom-detail")

        assert response.status_code == _ConflictError.status_code
        assert response.json() == {
            "error_code": _ConflictError.error_code,
            "detail": CUSTOM_DETAIL,
        }

    async def test_raise_unauthorized_exception_returns_www_authenticate_header(
        self,
    ) -> None:
        async with _build_client() as client:
            response = await client.get("/unauthorized")

        assert response.status_code == _UnauthorizedError.status_code
        assert response.headers["www-authenticate"] == "Bearer"

    async def test_raise_exception_without_headers_returns_no_www_authenticate(
        self,
    ) -> None:
        async with _build_client() as client:
            response = await client.get("/conflict")

        assert "www-authenticate" not in response.headers

    @pytest.mark.parametrize("status_code", SERVER_ERROR_STATUS_CODES, ids=str)
    async def test_raise_server_error_status_logs_error_with_traceback(
        self, status_code: int
    ) -> None:
        with capture_logs() as logs:
            async with _build_client() as client:
                response = await client.get(f"/app-error/{status_code}")

        assert response.status_code == status_code
        assert len(logs) == 1
        assert logs[0]["event"] == "app_exception"
        assert logs[0]["log_level"] == "error"
        assert logs[0]["method"] == "GET"
        assert logs[0]["path"] == f"/app-error/{status_code}"
        assert logs[0]["status_code"] == status_code
        assert logs[0]["error_code"] == _ConflictError.error_code
        assert isinstance(logs[0]["exc_info"], AppException)

    @pytest.mark.parametrize("status_code", CLIENT_ERROR_STATUS_CODES, ids=str)
    async def test_raise_client_error_status_does_not_log(
        self, status_code: int
    ) -> None:
        with capture_logs() as logs:
            async with _build_client() as client:
                response = await client.get(f"/app-error/{status_code}")

        assert response.status_code == status_code
        assert logs == []


class TestHttpExceptionHandler:
    async def test_request_unknown_route_returns_404_http_error(self) -> None:
        async with _build_client() as client:
            response = await client.get("/does-not-exist")

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json() == {"error_code": "HTTP_ERROR", "detail": "Not Found"}

    async def test_request_wrong_method_returns_405_with_allow_header(self) -> None:
        async with _build_client() as client:
            response = await client.post("/only-get")

        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
        assert response.json() == {
            "error_code": "HTTP_ERROR",
            "detail": "Method Not Allowed",
        }
        assert "GET" in response.headers["allow"]

    @pytest.mark.parametrize(
        ("method", "path"),
        FRAMEWORK_ERROR_REQUESTS,
        ids=["unknown_route", "wrong_method"],
    )
    async def test_request_framework_error_does_not_log(
        self, method: str, path: str
    ) -> None:
        with capture_logs() as logs:
            async with _build_client() as client:
                await client.request(method, path)

        assert logs == []


class TestValidationHandler:
    async def test_post_invalid_body_returns_422_validation_error(self) -> None:
        invalid_body = {
            key: value for key, value in VALID_BODY.items() if key != "name"
        }

        async with _build_client() as client:
            response = await client.post("/validate", json=invalid_body)

        response_body = response.json()

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response_body["error_code"] == "VALIDATION_ERROR"
        assert response_body["detail"] == "Request validation failed"
        assert isinstance(response_body["errors"], list)
        assert len(response_body["errors"]) == 1

    async def test_post_invalid_nested_field_joins_location_with_arrow(self) -> None:
        invalid_body = {**VALID_BODY, "address": {}}

        async with _build_client() as client:
            response = await client.post("/validate", json=invalid_body)

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["errors"][0]["field"] == "body -> address -> zip_code"

    async def test_post_validator_value_error_strips_message_prefix(self) -> None:
        invalid_body = {**VALID_BODY, "even_number": 3}

        async with _build_client() as client:
            response = await client.post("/validate", json=invalid_body)

        error = response.json()["errors"][0]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert error["field"] == "body -> even_number"
        assert error["message"] == "must be even"
        assert error["type"] == "value_error"

    async def test_post_invalid_field_omits_input_and_ctx(self) -> None:
        invalid_body = {**VALID_BODY, "name": "ab"}

        async with _build_client() as client:
            response = await client.post("/validate", json=invalid_body)

        error = response.json()["errors"][0]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert set(error) == {"field", "message", "type"}
        assert error["type"] == "string_too_short"

    async def test_post_multiple_invalid_fields_returns_all_errors(self) -> None:
        invalid_body = {"even_number": 3, "address": {"zip_code": "12345"}}

        async with _build_client() as client:
            response = await client.post("/validate", json=invalid_body)

        errors = response.json()["errors"]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert len(errors) == 2
        assert {error["field"] for error in errors} == {
            "body -> name",
            "body -> even_number",
        }

    async def test_post_invalid_body_does_not_log(self) -> None:
        with capture_logs() as logs:
            async with _build_client() as client:
                await client.post("/validate", json={})

        assert logs == []


class TestRateLimitHandler:
    async def test_request_over_limit_returns_429_rate_limit_exceeded(
        self, limiter_on: None
    ) -> None:
        async with _build_client() as client:
            first_response = await client.get("/limited")
            second_response = await client.get("/limited")

        assert first_response.status_code == status.HTTP_200_OK
        assert second_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert second_response.json() == {
            "error_code": "RATE_LIMIT_EXCEEDED",
            "detail": "Too many requests",
        }

    async def test_request_over_limit_returns_rate_limit_headers(
        self, limiter_on: None
    ) -> None:
        async with _build_client() as client:
            await client.get("/limited")
            response = await client.get("/limited")

        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert response.headers["x-ratelimit-limit"] == "1"
        assert response.headers["x-ratelimit-remaining"] == "0"
        assert "x-ratelimit-reset" in response.headers
        assert "retry-after" in response.headers

    async def test_request_over_limit_logs_warning(self, limiter_on: None) -> None:
        async with _build_client() as client:
            await client.get("/limited")

            with capture_logs() as logs:
                response = await client.get("/limited")

        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert len(logs) == 1
        assert logs[0]["event"] == "rate_limit_exceeded"
        assert logs[0]["log_level"] == "warning"
        assert logs[0]["method"] == "GET"
        assert logs[0]["path"] == "/limited"


class TestUnhandledExceptionHandler:
    async def test_raise_unexpected_exception_returns_generic_500(self) -> None:
        async with _build_client() as client:
            response = await client.get("/boom")

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json() == {
            "error_code": "INTERNAL_SERVER_ERROR",
            "detail": "Internal server error",
        }

    async def test_raise_unexpected_exception_does_not_expose_message(self) -> None:
        async with _build_client() as client:
            response = await client.get("/boom")

        assert SECRET_MESSAGE not in response.text

    async def test_raise_unexpected_exception_logs_error_with_traceback(self) -> None:
        with capture_logs() as logs:
            async with _build_client() as client:
                await client.get("/boom")

        assert len(logs) == 1
        assert logs[0]["event"] == "unhandled_exception"
        assert logs[0]["log_level"] == "error"
        assert logs[0]["method"] == "GET"
        assert logs[0]["path"] == "/boom"
        assert isinstance(logs[0]["exc_info"], RuntimeError)
