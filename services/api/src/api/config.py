"""Settings from environment variables; in local development also from the repo-root .env."""

from functools import cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# services/api/src/api/config.py -> repo root is four levels up
REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    # Real environment variables win over values from .env.
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    redis_host: str = "localhost"
    redis_port: int = 6379

    s3_access_key: str
    s3_secret_key: str
    s3_host: str = "localhost"
    s3_port: int = 9000
    s3_bucket: str = "utility"

    max_upload_mb: int = 512
    cors_origins: list[str] = ["http://localhost:3000"]

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/0"

    @property
    def s3_endpoint_url(self) -> str:
        return f"http://{self.s3_host}:{self.s3_port}"


@cache
def get_settings() -> Settings:
    """Read settings once per process."""
    return Settings()
