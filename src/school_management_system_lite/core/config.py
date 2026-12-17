import os
from functools import lru_cache
from typing import Annotated, Literal
from urllib.parse import quote, urlsplit

from pydantic import EmailStr, Field, SecretStr, StringConstraints, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

_ENV_FILE = ".env.test" if os.getenv("ENVIRONMENT", "development") == "test" else ".env"

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="forbid",
        env_ignore_empty=True,
        hide_input_in_errors=True,
    )

    # APPLICATION
    APP_URL: str
    ENVIRONMENT: Literal["development", "test"]
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # DATABASE
    DB_HOST: NonEmptyStr
    DB_PORT: int = Field(ge=1, le=65535)
    DB_USER: NonEmptyStr
    DB_PASSWORD: SecretStr
    DB_NAME: NonEmptyStr

    DB_POOL_TIMEOUT: int = Field(ge=1, le=30, default=5)
    DB_CONNECT_TIMEOUT: int = Field(ge=1, le=60, default=5)
    DB_COMMAND_TIMEOUT: int = Field(ge=1, le=10, default=5)

    # REDIS
    REDIS_HOST: NonEmptyStr
    REDIS_PORT: int = Field(ge=1, le=65535)
    REDIS_PASSWORD: SecretStr | None = None
    REDIS_DB: int = Field(ge=0, le=15)

    REDIS_SOCKET_CONNECT_TIMEOUT: float = Field(ge=0.5, le=2, default=0.5)
    REDIS_SOCKET_TIMEOUT: float = Field(ge=0.5, le=2, default=0.5)

    # JWT
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    JWT_SECRET_KEY: SecretStr = Field(min_length=32)

    # AUTHENTICATION
    ACCESS_TOKEN_EXPIRES_MINUTES: int = Field(ge=15, le=60, default=30)

    ACTIVATION_TOKEN_EXPIRES_HOURS: int = Field(ge=2, le=72, default=48)
    PASSWORD_RESET_TOKEN_EXPIRES_MINUTES: int = Field(ge=15, le=120, default=30)
    EMAIL_CHANGE_TOKEN_EXPIRES_MINUTES: int = Field(ge=1, le=60, default=15)

    # EMAIL WORKER
    EMAIL_WORKER_INTERVAL: int = Field(ge=1, le=600, default=60)
    EMAIL_WORKER_BATCH_SIZE: int = Field(ge=1, le=50, default=10)

    # MAILTRAP
    MAIL_FROM: EmailStr = "noreply@sms-lite.org"
    MAIL_FROM_NAME: NonEmptyStr = "SMS Lite"
    MAILTRAP_HOST: NonEmptyStr
    MAILTRAP_PORT: int = Field(ge=1, le=65535)
    MAILTRAP_USERNAME: SecretStr
    MAILTRAP_PASSWORD: SecretStr

    @field_validator("APP_URL")
    @classmethod
    def _validate_app_url(cls, value: str) -> str:
        value = value.strip()

        try:
            parts = urlsplit(value)
            _ = parts.port

        except ValueError:
            raise ValueError("APP_URL must be a valid http or https URL") from None

        if parts.scheme not in {"http", "https"}:
            raise ValueError("APP_URL must use the http or https scheme")

        if not parts.hostname:
            raise ValueError("APP_URL must include a host")

        if parts.username is not None or parts.password is not None:
            raise ValueError("APP_URL must not contain credentials")

        if "?" in value or "#" in value:
            raise ValueError("APP_URL must not contain a query string or fragment")

        return value.rstrip("/")

    @property
    def DATABASE_URL(self) -> str:
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.DB_USER,
            password=self.DB_PASSWORD.get_secret_value(),
            host=self.DB_HOST,
            port=self.DB_PORT,
            database=self.DB_NAME,
        ).render_as_string(hide_password=False)

    @property
    def REDIS_URL(self) -> str:
        if self.REDIS_PASSWORD is not None:
            password = quote(self.REDIS_PASSWORD.get_secret_value(), safe="")

            return f"redis://:{password}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    @property
    def LIMITER_STORAGE_URI(self) -> str:
        return (
            f"{self.REDIS_URL}"
            f"?socket_connect_timeout={self.REDIS_SOCKET_CONNECT_TIMEOUT}"
            f"&socket_timeout={self.REDIS_SOCKET_TIMEOUT}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
