from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    APP_NAME: str = "SnackFlow ERP"
    APP_ENV: str = "development"
    DATABASE_URL: str = (
        "postgresql+psycopg://snackflow:snackflow_dev_password@db:5432/snackflow"
    )
    TEST_DATABASE_URL: str = (
        "postgresql+psycopg://snackflow:snackflow_dev_password@db:5432/snackflow_test"
    )
    JWT_SECRET_KEY: str = "change-this-in-production-to-a-long-random-secret"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
