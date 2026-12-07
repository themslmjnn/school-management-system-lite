import importlib
import os
from collections.abc import Iterator
from typing import Any
from urllib.parse import unquote, urlsplit

import pytest
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from school_management_system_lite.core import config as config_module
from school_management_system_lite.core.config import Settings

ORIGINAL_ENVIRONMENT = os.environ.get("ENVIRONMENT")

VALID_SETTINGS: dict[str, Any] = {
    "ENVIRONMENT": "test",
    "APP_URL": "http://localhost:8000",
    "DB_HOST": "localhost",
    "DB_PORT": 5432,
    "DB_USER": "postgres",
    "DB_PASSWORD": "db-password",
    "DB_NAME": "School_Management_System_Lite_test",
    "REDIS_HOST": "localhost",
    "REDIS_PORT": 6379,
    "REDIS_DB": 1,
    "JWT_SECRET_KEY": "k" * 32,
    "MAILTRAP_HOST": "sandbox.smtp.mailtrap.io",
    "MAILTRAP_PORT": 587,
    "MAILTRAP_USERNAME": "mailtrap-user",
    "MAILTRAP_PASSWORD": "mailtrap-password",
}

REQUIRED_FIELDS = list(VALID_SETTINGS)

NON_DEFAULT_SETTINGS: dict[str, Any] = {
    "APP_URL": "https://sms-lite.org/sms",
    "ENVIRONMENT": "development",
    "LOG_LEVEL": "DEBUG",
    "DB_HOST": "db.internal",
    "DB_PORT": 5433,
    "DB_USER": "sms_user",
    "DB_PASSWORD": "db-secret",
    "DB_NAME": "sms_dev",
    "DB_POOL_TIMEOUT": 7,
    "DB_CONNECT_TIMEOUT": 8,
    "DB_COMMAND_TIMEOUT": 9,
    "REDIS_HOST": "redis.internal",
    "REDIS_PORT": 6380,
    "REDIS_PASSWORD": "redis-secret",
    "REDIS_DB": 3,
    "REDIS_SOCKET_CONNECT_TIMEOUT": 1.5,
    "REDIS_SOCKET_TIMEOUT": 1.25,
    "JWT_ALGORITHM": "HS256",
    "JWT_SECRET_KEY": "j" * 40,
    "ACCESS_TOKEN_EXPIRES_MINUTES": 20,
    "ACTIVATION_TOKEN_EXPIRES_HOURS": 10,
    "PASSWORD_RESET_TOKEN_EXPIRES_MINUTES": 45,
    "EMAIL_CHANGE_TOKEN_EXPIRES_MINUTES": 5,
    "EMAIL_WORKER_INTERVAL": 120,
    "EMAIL_WORKER_BATCH_SIZE": 25,
    "MAIL_FROM": "admin@sms-lite.org",
    "MAIL_FROM_NAME": "School Admin",
    "MAILTRAP_HOST": "smtp.internal",
    "MAILTRAP_PORT": 2525,
    "MAILTRAP_USERNAME": "mt-user",
    "MAILTRAP_PASSWORD": "mt-pass",
}

SECRET_VALUES: dict[str, str] = {
    "DB_PASSWORD": "db-secret-value",
    "REDIS_PASSWORD": "redis-secret-value",
    "JWT_SECRET_KEY": "jwt-secret-value-" + "x" * 20,
    "MAILTRAP_USERNAME": "mailtrap-user-secret",
    "MAILTRAP_PASSWORD": "mailtrap-pass-secret",
}
SECRET_FIELDS = list(SECRET_VALUES)

NON_EMPTY_FIELDS = [
    "DB_HOST",
    "DB_USER",
    "DB_NAME",
    "REDIS_HOST",
    "MAIL_FROM_NAME",
    "MAILTRAP_HOST",
]

BOUNDED_FIELDS: list[tuple[str, float, float, float]] = [
    ("DB_PORT", 1, 65535, 1),
    ("DB_POOL_TIMEOUT", 1, 30, 1),
    ("DB_CONNECT_TIMEOUT", 1, 60, 1),
    ("DB_COMMAND_TIMEOUT", 1, 10, 1),
    ("REDIS_PORT", 1, 65535, 1),
    ("REDIS_DB", 0, 15, 1),
    ("REDIS_SOCKET_CONNECT_TIMEOUT", 0.5, 2, 0.01),
    ("REDIS_SOCKET_TIMEOUT", 0.5, 2, 0.01),
    ("ACCESS_TOKEN_EXPIRES_MINUTES", 15, 60, 1),
    ("ACTIVATION_TOKEN_EXPIRES_HOURS", 2, 72, 1),
    ("PASSWORD_RESET_TOKEN_EXPIRES_MINUTES", 15, 120, 1),
    ("EMAIL_CHANGE_TOKEN_EXPIRES_MINUTES", 1, 60, 1),
    ("EMAIL_WORKER_INTERVAL", 1, 600, 1),
    ("EMAIL_WORKER_BATCH_SIZE", 1, 50, 1),
    ("MAILTRAP_PORT", 1, 65535, 1),
]

ACCEPTED_BOUNDARY_CASES = [
    pytest.param(field, value, id=f"{field.lower()}-{label}")
    for field, minimum, maximum, _ in BOUNDED_FIELDS
    for label, value in (("minimum", minimum), ("maximum", maximum))
]

REJECTED_BOUNDARY_CASES = [
    pytest.param(field, value, id=f"{field.lower()}-{label}")
    for field, minimum, maximum, step in BOUNDED_FIELDS
    for label, value in (
        ("below_minimum", round(minimum - step, 2)),
        ("above_maximum", round(maximum + step, 2)),
    )
]

ACCEPTED_LITERAL_CASES = [
    pytest.param("ENVIRONMENT", "development", id="environment-development"),
    pytest.param("ENVIRONMENT", "test", id="environment-test"),
    pytest.param("LOG_LEVEL", "DEBUG", id="log_level-debug"),
    pytest.param("LOG_LEVEL", "INFO", id="log_level-info"),
    pytest.param("LOG_LEVEL", "WARNING", id="log_level-warning"),
    pytest.param("LOG_LEVEL", "ERROR", id="log_level-error"),
    pytest.param("LOG_LEVEL", "CRITICAL", id="log_level-critical"),
    pytest.param("JWT_ALGORITHM", "HS256", id="jwt_algorithm-hs256"),
]

REJECTED_LITERAL_CASES = [
    pytest.param("ENVIRONMENT", "production", id="environment-production"),
    pytest.param("ENVIRONMENT", "Test", id="environment-wrong_case"),
    pytest.param("LOG_LEVEL", "TRACE", id="log_level-unknown"),
    pytest.param("LOG_LEVEL", "debug", id="log_level-lowercase"),
    pytest.param("JWT_ALGORITHM", "HS512", id="jwt_algorithm-hs512"),
    pytest.param("JWT_ALGORITHM", "none", id="jwt_algorithm-none"),
]

APP_URL_NORMALIZATION_CASES = [
    pytest.param(
        "http://localhost:8000", "http://localhost:8000", id="no_trailing_slash"
    ),
    pytest.param(
        "http://localhost:8000/", "http://localhost:8000", id="trailing_slash"
    ),
    pytest.param(
        "http://localhost:8000//", "http://localhost:8000", id="many_trailing_slashes"
    ),
    pytest.param(
        "  http://localhost:8000/  ", "http://localhost:8000", id="surrounding_spaces"
    ),
    pytest.param("https://sms-lite.org", "https://sms-lite.org", id="https"),
    pytest.param(
        "https://sms-lite.org/sms/", "https://sms-lite.org/sms", id="path_prefix"
    ),
]

APP_URL_REJECTED_CASES = [
    pytest.param("", id="empty"),
    pytest.param("localhost:8000", id="no_scheme"),
    pytest.param("//localhost:8000", id="scheme_relative"),
    pytest.param("ftp://localhost", id="ftp_scheme"),
    pytest.param("htp://localhost:8000", id="typo_scheme"),
    pytest.param("http://", id="no_host"),
    pytest.param("http://localhost:99999", id="port_out_of_range"),
    pytest.param("http://localhost:abc", id="port_not_numeric"),
    pytest.param("http://user:pass@localhost", id="user_and_password"),
    pytest.param("http://user@localhost", id="user_only"),
    pytest.param("http://localhost/?a=1", id="query_string"),
    pytest.param("http://localhost?", id="empty_query_string"),
    pytest.param("http://localhost/#section", id="fragment"),
]

MAIL_FROM_NORMALIZATION_CASES = [
    pytest.param("noreply@sms-lite.org", "noreply@sms-lite.org", id="plain_address"),
    pytest.param(
        "noreply@SMS-Lite.ORG", "noreply@sms-lite.org", id="domain_lowercased"
    ),
    pytest.param(
        "SMS Lite <noreply@sms-lite.org>",
        "noreply@sms-lite.org",
        id="display_name_form",
    ),
]

MAIL_FROM_REJECTED_CASES = [
    pytest.param("noreply", id="no_at_sign"),
    pytest.param("noreply@", id="no_domain"),
    pytest.param("@sms-lite.org", id="no_local_part"),
    pytest.param("noreply@sms-lite.test", id="special_use_test_domain"),
    pytest.param("noreply@localhost", id="localhost_domain"),
]

DATABASE_SPECIAL_USER = "us@er:name/1"
DATABASE_SPECIAL_PASSWORD = "p@ss:w/rd%41"
REDIS_SPECIAL_PASSWORD = "p@ss:w/rd%41#?"


class _FakeSettings:
    pass


def _build_settings(**overrides: Any) -> Settings:
    return Settings(_env_file=None, **{**VALID_SETTINGS, **overrides})


def _build_settings_without(field: str) -> Settings:
    kwargs = {key: value for key, value in VALID_SETTINGS.items() if key != field}

    return Settings(_env_file=None, **kwargs)


def _failed_fields(error: ValidationError) -> set[str]:
    return {str(detail["loc"][0]) for detail in error.errors()}


def _error_types(error: ValidationError) -> set[str]:
    return {detail["type"] for detail in error.errors()}


def _reload_with_environment(
    monkeypatch: pytest.MonkeyPatch, environment: str | None
) -> str:
    with monkeypatch.context() as patch:
        if environment is None:
            patch.delenv("ENVIRONMENT", raising=False)
        else:
            patch.setenv("ENVIRONMENT", environment)

        reloaded = importlib.reload(config_module)

    return str(reloaded.Settings.model_config["env_file"])


def _env_file_for(monkeypatch: pytest.MonkeyPatch, environment: str | None) -> str:
    try:
        return _reload_with_environment(monkeypatch, environment)

    finally:
        _reload_with_environment(monkeypatch, ORIGINAL_ENVIRONMENT)


@pytest.fixture(autouse=True)
def _clear_settings_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for field_name in Settings.model_fields:
        monkeypatch.delenv(field_name, raising=False)


@pytest.fixture
def isolated_settings_cache(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(config_module, "Settings", _FakeSettings)
    config_module.get_settings.cache_clear()

    yield

    monkeypatch.undo()
    config_module.get_settings.cache_clear()


class TestSuccess:
    def test_init_with_all_values_sets_every_field(self) -> None:
        settings = _build_settings(**NON_DEFAULT_SETTINGS)

        assert settings.APP_URL == "https://sms-lite.org/sms"
        assert settings.ENVIRONMENT == "development"
        assert settings.LOG_LEVEL == "DEBUG"
        assert settings.DB_HOST == "db.internal"
        assert settings.DB_PORT == 5433
        assert settings.DB_USER == "sms_user"
        assert settings.DB_PASSWORD.get_secret_value() == "db-secret"
        assert settings.DB_NAME == "sms_dev"
        assert settings.DB_POOL_TIMEOUT == 7
        assert settings.DB_CONNECT_TIMEOUT == 8
        assert settings.DB_COMMAND_TIMEOUT == 9
        assert settings.REDIS_HOST == "redis.internal"
        assert settings.REDIS_PORT == 6380
        assert settings.REDIS_PASSWORD is not None
        assert settings.REDIS_PASSWORD.get_secret_value() == "redis-secret"
        assert settings.REDIS_DB == 3
        assert settings.REDIS_SOCKET_CONNECT_TIMEOUT == 1.5
        assert settings.REDIS_SOCKET_TIMEOUT == 1.25
        assert settings.JWT_ALGORITHM == "HS256"
        assert settings.JWT_SECRET_KEY.get_secret_value() == "j" * 40
        assert settings.ACCESS_TOKEN_EXPIRES_MINUTES == 20
        assert settings.ACTIVATION_TOKEN_EXPIRES_HOURS == 10
        assert settings.PASSWORD_RESET_TOKEN_EXPIRES_MINUTES == 45
        assert settings.EMAIL_CHANGE_TOKEN_EXPIRES_MINUTES == 5
        assert settings.EMAIL_WORKER_INTERVAL == 120
        assert settings.EMAIL_WORKER_BATCH_SIZE == 25
        assert settings.MAIL_FROM == "admin@sms-lite.org"
        assert settings.MAIL_FROM_NAME == "School Admin"
        assert settings.MAILTRAP_HOST == "smtp.internal"
        assert settings.MAILTRAP_PORT == 2525
        assert settings.MAILTRAP_USERNAME.get_secret_value() == "mt-user"
        assert settings.MAILTRAP_PASSWORD.get_secret_value() == "mt-pass"

    def test_init_with_only_required_fields_uses_defaults(self) -> None:
        settings = _build_settings()

        assert settings.LOG_LEVEL == "INFO"
        assert settings.JWT_ALGORITHM == "HS256"
        assert settings.DB_POOL_TIMEOUT == 5
        assert settings.DB_CONNECT_TIMEOUT == 5
        assert settings.DB_COMMAND_TIMEOUT == 5
        assert settings.REDIS_PASSWORD is None
        assert settings.REDIS_SOCKET_CONNECT_TIMEOUT == 0.5
        assert settings.REDIS_SOCKET_TIMEOUT == 0.5
        assert settings.ACCESS_TOKEN_EXPIRES_MINUTES == 30
        assert settings.ACTIVATION_TOKEN_EXPIRES_HOURS == 48
        assert settings.PASSWORD_RESET_TOKEN_EXPIRES_MINUTES == 30
        assert settings.EMAIL_CHANGE_TOKEN_EXPIRES_MINUTES == 15
        assert settings.EMAIL_WORKER_INTERVAL == 60
        assert settings.EMAIL_WORKER_BATCH_SIZE == 10
        assert settings.MAIL_FROM == "noreply@sms-lite.org"
        assert settings.MAIL_FROM_NAME == "SMS Lite"


class TestEnvSource:
    def test_init_with_env_var_set_reads_value_from_environment(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("LOG_LEVEL", "DEBUG")

        settings = _build_settings()

        assert settings.LOG_LEVEL == "DEBUG"

    @pytest.mark.parametrize(
        ("field", "expected_value"),
        [
            pytest.param("LOG_LEVEL", "INFO", id="log_level"),
            pytest.param("REDIS_PASSWORD", None, id="redis_password"),
        ],
    )
    def test_init_with_empty_env_var_ignores_it(
        self,
        monkeypatch: pytest.MonkeyPatch,
        field: str,
        expected_value: str | None,
    ) -> None:
        monkeypatch.setenv(field, "")

        settings = _build_settings()

        assert getattr(settings, field) == expected_value


class TestRequiredFields:
    @pytest.mark.parametrize("field", REQUIRED_FIELDS)
    def test_init_without_required_field_raises_missing_error(self, field: str) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings_without(field)

        assert _failed_fields(exc_info.value) == {field}
        assert _error_types(exc_info.value) == {"missing"}


class TestBounds:
    @pytest.mark.parametrize(("field", "value"), ACCEPTED_BOUNDARY_CASES)
    def test_init_with_value_on_boundary_accepts_value(
        self, field: str, value: float
    ) -> None:
        settings = _build_settings(**{field: value})

        assert getattr(settings, field) == value

    @pytest.mark.parametrize(("field", "value"), REJECTED_BOUNDARY_CASES)
    def test_init_with_value_outside_boundary_raises_validation_error(
        self, field: str, value: float
    ) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings(**{field: value})

        assert _failed_fields(exc_info.value) == {field}


class TestJwtSecret:
    def test_init_with_32_character_key_accepts_key(self) -> None:
        settings = _build_settings(JWT_SECRET_KEY="k" * 32)

        assert settings.JWT_SECRET_KEY.get_secret_value() == "k" * 32

    def test_init_with_longer_key_accepts_key(self) -> None:
        settings = _build_settings(JWT_SECRET_KEY="k" * 64)

        assert settings.JWT_SECRET_KEY.get_secret_value() == "k" * 64

    @pytest.mark.parametrize(
        "key",
        [
            pytest.param("k" * 31, id="31_characters"),
            pytest.param("", id="empty"),
        ],
    )
    def test_init_with_short_key_raises_validation_error(self, key: str) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings(JWT_SECRET_KEY=key)

        assert _failed_fields(exc_info.value) == {"JWT_SECRET_KEY"}


class TestLiterals:
    @pytest.mark.parametrize(("field", "value"), ACCEPTED_LITERAL_CASES)
    def test_init_with_allowed_value_accepts_value(
        self, field: str, value: str
    ) -> None:
        settings = _build_settings(**{field: value})

        assert getattr(settings, field) == value

    @pytest.mark.parametrize(("field", "value"), REJECTED_LITERAL_CASES)
    def test_init_with_disallowed_value_raises_validation_error(
        self, field: str, value: str
    ) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings(**{field: value})

        assert _failed_fields(exc_info.value) == {field}


class TestNonEmptyStr:
    @pytest.mark.parametrize("field", NON_EMPTY_FIELDS)
    @pytest.mark.parametrize(
        "value",
        [
            pytest.param("", id="empty"),
            pytest.param("   ", id="whitespace"),
        ],
    )
    def test_init_with_blank_value_raises_validation_error(
        self, field: str, value: str
    ) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings(**{field: value})

        assert _failed_fields(exc_info.value) == {field}

    @pytest.mark.parametrize("field", NON_EMPTY_FIELDS)
    def test_init_with_padded_value_strips_whitespace(self, field: str) -> None:
        settings = _build_settings(**{field: "  some-value  "})

        assert getattr(settings, field) == "some-value"


class TestAppUrl:
    @pytest.mark.parametrize(("raw_url", "expected_url"), APP_URL_NORMALIZATION_CASES)
    def test_init_with_valid_url_returns_normalized_url(
        self, raw_url: str, expected_url: str
    ) -> None:
        settings = _build_settings(APP_URL=raw_url)

        assert settings.APP_URL == expected_url

    def test_init_with_normalized_url_allows_safe_link_building(self) -> None:
        settings = _build_settings(APP_URL="http://localhost:8000/")

        link = f"{settings.APP_URL}/activate"

        assert link == "http://localhost:8000/activate"

    @pytest.mark.parametrize("raw_url", APP_URL_REJECTED_CASES)
    def test_init_with_invalid_url_raises_validation_error(self, raw_url: str) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings(APP_URL=raw_url)

        assert _failed_fields(exc_info.value) == {"APP_URL"}

    def test_init_with_credentials_in_url_does_not_leak_them_in_error(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings(APP_URL="http://admin:hunter2@localhost")

        assert "hunter2" not in str(exc_info.value)


class TestMailFrom:
    @pytest.mark.parametrize(
        ("raw_address", "expected_address"), MAIL_FROM_NORMALIZATION_CASES
    )
    def test_init_with_valid_address_returns_normalized_address(
        self, raw_address: str, expected_address: str
    ) -> None:
        settings = _build_settings(MAIL_FROM=raw_address)

        assert settings.MAIL_FROM == expected_address

    @pytest.mark.parametrize("raw_address", MAIL_FROM_REJECTED_CASES)
    def test_init_with_invalid_address_raises_validation_error(
        self, raw_address: str
    ) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings(MAIL_FROM=raw_address)

        assert _failed_fields(exc_info.value) == {"MAIL_FROM"}


class TestSecretHandling:
    @pytest.mark.parametrize("field", SECRET_FIELDS)
    def test_repr_with_secrets_hides_secret_value(self, field: str) -> None:
        settings = _build_settings(**SECRET_VALUES)

        assert SECRET_VALUES[field] not in repr(settings)

    @pytest.mark.parametrize("field", SECRET_FIELDS)
    def test_str_with_secrets_hides_secret_value(self, field: str) -> None:
        settings = _build_settings(**SECRET_VALUES)

        assert SECRET_VALUES[field] not in str(settings)

    @pytest.mark.parametrize("field", SECRET_FIELDS)
    def test_model_dump_with_secrets_hides_secret_value(self, field: str) -> None:
        settings = _build_settings(**SECRET_VALUES)

        assert SECRET_VALUES[field] not in str(settings.model_dump())

    @pytest.mark.parametrize("field", SECRET_FIELDS)
    def test_model_dump_json_with_secrets_hides_secret_value(self, field: str) -> None:
        settings = _build_settings(**SECRET_VALUES)

        assert SECRET_VALUES[field] not in settings.model_dump_json()

    @pytest.mark.parametrize("field", SECRET_FIELDS)
    def test_init_with_other_invalid_field_hides_secret_value_in_error(
        self, field: str
    ) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings(**SECRET_VALUES, LOG_LEVEL="not-a-level")

        assert SECRET_VALUES[field] not in str(exc_info.value)

    def test_init_with_short_jwt_key_hides_key_in_error(self) -> None:
        short_key = "short-jwt-key-value"

        with pytest.raises(ValidationError) as exc_info:
            _build_settings(JWT_SECRET_KEY=short_key)

        assert short_key not in str(exc_info.value)


class TestExtraForbidden:
    def test_init_with_unknown_setting_raises_extra_forbidden_error(self) -> None:
        with pytest.raises(ValidationError) as exc_info:
            _build_settings(UNKNOWN_SETTING="value")

        assert _failed_fields(exc_info.value) == {"UNKNOWN_SETTING"}
        assert _error_types(exc_info.value) == {"extra_forbidden"}


class TestDatabaseUrl:
    def test_database_url_with_valid_settings_contains_every_part(self) -> None:
        settings = _build_settings(
            DB_HOST="db.internal",
            DB_PORT=5433,
            DB_USER="sms_user",
            DB_PASSWORD="db-password",
            DB_NAME="sms_dev",
        )

        url = make_url(settings.DATABASE_URL)

        assert url.drivername == "postgresql+asyncpg"
        assert url.host == "db.internal"
        assert url.port == 5433
        assert url.username == "sms_user"
        assert url.password == "db-password"
        assert url.database == "sms_dev"

    def test_database_url_with_special_characters_round_trips_credentials(
        self,
    ) -> None:
        settings = _build_settings(
            DB_USER=DATABASE_SPECIAL_USER,
            DB_PASSWORD=DATABASE_SPECIAL_PASSWORD,
        )

        url = make_url(settings.DATABASE_URL)

        assert url.username == DATABASE_SPECIAL_USER
        assert url.password == DATABASE_SPECIAL_PASSWORD

    def test_database_url_with_special_characters_keeps_url_parsable(self) -> None:
        settings = _build_settings(
            DB_USER=DATABASE_SPECIAL_USER,
            DB_PASSWORD=DATABASE_SPECIAL_PASSWORD,
            DB_HOST="db.internal",
            DB_PORT=5433,
        )

        url = make_url(settings.DATABASE_URL)

        assert url.host == "db.internal"
        assert url.port == 5433


class TestRedisUrl:
    def test_redis_url_without_password_has_no_credentials(self) -> None:
        settings = _build_settings(
            REDIS_HOST="redis.internal", REDIS_PORT=6380, REDIS_DB=3
        )

        assert settings.REDIS_URL == "redis://redis.internal:6380/3"

    def test_redis_url_with_database_zero_includes_database_zero(self) -> None:
        settings = _build_settings(REDIS_DB=0)

        assert urlsplit(settings.REDIS_URL).path == "/0"

    def test_redis_url_with_password_contains_every_part(self) -> None:
        settings = _build_settings(
            REDIS_HOST="redis.internal",
            REDIS_PORT=6380,
            REDIS_DB=3,
            REDIS_PASSWORD="plain-password",
        )

        parts = urlsplit(settings.REDIS_URL)

        assert parts.scheme == "redis"
        assert parts.username == ""
        assert parts.password == "plain-password"
        assert parts.hostname == "redis.internal"
        assert parts.port == 6380
        assert parts.path == "/3"

    def test_redis_url_with_special_characters_round_trips_password(self) -> None:
        settings = _build_settings(REDIS_PASSWORD=REDIS_SPECIAL_PASSWORD)

        parts = urlsplit(settings.REDIS_URL)

        assert parts.password is not None
        assert unquote(parts.password) == REDIS_SPECIAL_PASSWORD

    def test_redis_url_with_special_characters_keeps_url_parsable(self) -> None:
        settings = _build_settings(
            REDIS_PASSWORD=REDIS_SPECIAL_PASSWORD,
            REDIS_HOST="redis.internal",
            REDIS_PORT=6380,
            REDIS_DB=3,
        )

        parts = urlsplit(settings.REDIS_URL)

        assert parts.netloc.count("@") == 1
        assert parts.hostname == "redis.internal"
        assert parts.port == 6380
        assert parts.path == "/3"


class TestEnvFile:
    @pytest.mark.parametrize(
        ("environment", "expected_env_file"),
        [
            pytest.param("test", ".env.test", id="test"),
            pytest.param("development", ".env", id="development"),
            pytest.param("anything-else", ".env", id="unrecognized"),
            pytest.param(None, ".env", id="unset"),
        ],
    )
    def test_import_with_environment_selects_matching_env_file(
        self,
        monkeypatch: pytest.MonkeyPatch,
        environment: str | None,
        expected_env_file: str,
    ) -> None:
        env_file = _env_file_for(monkeypatch, environment)

        assert env_file == expected_env_file


@pytest.mark.usefixtures("isolated_settings_cache")
class TestGetSettings:
    def test_get_settings_called_twice_returns_same_instance(self) -> None:
        first_call = config_module.get_settings()
        second_call = config_module.get_settings()

        assert first_call is second_call

    def test_get_settings_after_cache_clear_returns_new_instance(self) -> None:
        first_call = config_module.get_settings()

        config_module.get_settings.cache_clear()
        second_call = config_module.get_settings()

        assert first_call is not second_call
