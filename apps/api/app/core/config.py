from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ITOPS-19 Access Provisioning API"
    environment: str = "local"

    database_url: str = "postgresql+asyncpg://itops:itops@localhost:5432/itops"

    jwt_secret: str = "dev-only-secret-change-me-in-env-file-32b"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    cors_origins: list[str] = ["http://localhost:3000"]

    # Approved versions of the access rules. policies/access-rules.yaml is only used while this is empty.
    policy_store_dir: Path = API_ROOT / "data"

    openai_api_key: str | None = None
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
