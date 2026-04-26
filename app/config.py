from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_name: str = "fitbit-shim"
    debug: bool = False
    secret_key: str = "changeme-in-production"

    # Database
    database_url: str = "postgresql+asyncpg://fitbit:fitbit@db:5432/fitbit_shim"

    # Fitbit OAuth2
    fitbit_client_id: str
    fitbit_client_secret: str
    fitbit_redirect_uri: str = "http://localhost:8000/auth/fitbit/callback"
    fitbit_auth_url: str = "https://www.fitbit.com/oauth2/authorize"
    fitbit_token_url: str = "https://api.fitbit.com/oauth2/token"
    fitbit_api_base: str = "https://api.fitbit.com/1/user"

    # Retry worker
    worker_poll_interval_seconds: int = 30   # how often the worker polls for pending jobs
    upload_max_retries: int = 5
    upload_retry_backoff_base: int = 2       # exponential backoff base (seconds)

    class Config:
        env_file = ".env"


@lru_cache
def get_settings() -> Settings:
    return Settings()
