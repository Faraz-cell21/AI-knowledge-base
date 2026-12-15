from pathlib import Path

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

MIN_AUTH_SECRET_KEY_LENGTH = 32


class Settings(BaseSettings):
    """Application settings.

    Every environment-specific value (hosts, origins, credentials, secrets)
    comes from the environment or the project-root `.env` file. Only
    non-sensitive tuning and the local Redis broker URL have defaults here.
    """

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Universal AI Knowledge Base"
    app_version: str = "0.1.0"
    environment: str
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    # CORS
    allowed_origins: list[str]

    # Database
    database_url: SecretStr
    database_echo: bool = False

    # Local Redis broker
    redis_url: SecretStr = SecretStr("redis://127.0.0.1:6379/0")

    # Authentication
    auth_secret_key: SecretStr
    auth_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, gt=0)
    refresh_token_expire_days: int = Field(default=7, gt=0)

    @field_validator("auth_secret_key")
    @classmethod
    def validate_auth_secret_key(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < MIN_AUTH_SECRET_KEY_LENGTH:
            raise ValueError(
                f"AUTH_SECRET_KEY must contain at least {MIN_AUTH_SECRET_KEY_LENGTH} characters."
            )

        return value

    @model_validator(mode="after")
    def validate_auth_configuration(self) -> "Settings":
        if self.environment.lower() == "production" and self.debug:
            raise ValueError("DEBUG must be false in production.")

        if self.auth_algorithm != "HS256":
            raise ValueError("Only HS256 is currently supported.")

        return self


settings = Settings()
