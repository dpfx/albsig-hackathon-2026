"""Application settings, read from environment variables (set in compose.yaml)."""

from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Required, no default: compose.yaml builds it from the credentials in .env.
    database_url: str
    # Folder with the CSV files to import; the host folder data/ is mounted here (compose.yaml).
    data_dir: Path = Path("/data")
    # Cache for the analysis endpoints (compose.yaml: redis://redis:6379/0). Empty = no cache.
    redis_url: str | None = None


settings = Settings()


def get_data_dir() -> Path:
    """The folder with the CSV files; a dependency so tests can swap it."""
    return settings.data_dir
