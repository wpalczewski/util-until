"""Worker settings from environment variables; in local development also from the repo-root .env.

The same variables as in services/api (services do not share code, so this is a small copy).
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# services/parser-py/src/parser_py/config.py -> repo root is four levels up
REPO_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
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

    # A job is tried at most this many times when a worker dies while parsing it.
    worker_max_deliveries: int = 3
    # A job unacknowledged for this long is treated as abandoned by a dead worker.
    # Must be longer than parsing one demo takes (~20 s, docs/benchmarks.md).
    worker_claim_idle_seconds: int = 300

    @property
    def postgres_url(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/0"

    @property
    def s3_endpoint_url(self) -> str:
        return f"http://{self.s3_host}:{self.s3_port}"
