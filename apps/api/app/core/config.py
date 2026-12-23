from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.enums import StorageBackend

API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ITOPS-19 Access Provisioning API"
    environment: str = "local"

    storage_backend: StorageBackend = StorageBackend.MEMORY
    # Port 5433 is the one docker-compose.yml publishes.
    database_url: str = "postgresql+asyncpg://itops:itops@localhost:5433/itops"
    # Off only where one engine serves several event loops (the test suite): each session then opens its own connection.
    database_pool_enabled: bool = True
    database_pool_size: int = 5
    database_max_overflow: int = 10
    database_connect_timeout_seconds: float = 10.0

    jwt_secret: str = "dev-only-secret-change-me-in-env-file-32b"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    cors_origins: list[str] = ["http://localhost:3000"]

    # Approved versions of the access rules. policies/access-rules.yaml is only used while this is empty.
    policy_store_dir: Path = API_ROOT / "data"

    # SecretStr keeps the key out of logs and reprs; read it with get_secret_value() only where it is sent.
    openai_api_key: SecretStr | None = None
    llm_model: str = "gpt-4o-mini"
    # Models an IT_ADMIN may pick for the access agent; llm_model is always allowed.
    agent_allowed_models: list[str] = ["gpt-4o-mini", "gpt-4o"]
    embedding_model: str = "text-embedding-3-small"

    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
