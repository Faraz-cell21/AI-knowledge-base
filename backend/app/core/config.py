from pathlib import Path

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

MIN_AUTH_SECRET_KEY_LENGTH = 32


class Settings(BaseSettings):
    """Application settings.

    Every environment-specific value (hosts, origins, credentials, secrets,
    model identifiers, paths) is required and must come from the environment
    or the project-root `.env` file. Only non-sensitive tuning has defaults here.
    Optional API keys default to unset, which disables the dependent feature.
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

    # Redis broker
    redis_url: SecretStr

    # Local embeddings
    embedding_model_name: str
    embedding_model_revision: str
    embedding_dimension: int = Field(gt=0)
    embedding_device: str
    embedding_cache_dir: Path
    embedding_batch_size: int = Field(default=16, gt=0)

    # Retrieval and answer generation
    qdrant_url: str
    qdrant_api_key: SecretStr | None = None
    qdrant_collection: str = Field(pattern=r"^[a-zA-Z0-9_-]+$")
    qdrant_timeout_seconds: float = Field(default=10.0, gt=0)
    rag_dense_score_threshold: float = Field(default=0.45, ge=-1, le=1)
    reranker_enabled: bool = True
    reranker_model_name: str = "cross-encoder/ms-marco-MiniLM-L6-v2"
    reranker_model_revision: str = "eeed17e3bfc6fa06a790f2d12a9501fec587fccf"
    reranker_batch_size: int = Field(default=16, gt=0)
    groq_api_key: SecretStr | None = None
    groq_base_url: str
    groq_model: str = Field(min_length=1)
    groq_timeout_seconds: float = Field(default=25.0, gt=0)

    # Authentication
    auth_secret_key: SecretStr
    auth_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, gt=0)
    refresh_token_expire_days: int = Field(default=7, gt=0)

    @field_validator("embedding_cache_dir")
    @classmethod
    def resolve_embedding_cache_dir(cls, value: Path) -> Path:
        # Relative paths are resolved from the project root, not the working directory.
        return value if value.is_absolute() else PROJECT_ROOT / value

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
