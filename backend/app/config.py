"""Application settings, read from environment variables (set in compose.yaml)."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Required, no default: compose.yaml builds it from the credentials in .env.
    database_url: str


settings = Settings()
