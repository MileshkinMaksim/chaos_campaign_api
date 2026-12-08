from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Chaos Campaign Manager API"
    VERSION: str = "0.2.0"
    API_V1_STR: str = "/api/v1"

    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgrespassword@localhost:5432/chaos_campaign"
    SECRET_KEY: str = "CHANGE_THIS_SECRET_KEY_IN_PRODUCTION"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    # Настройки HttpOnly Cookie
    COOKIE_NAME: str = "drcm_access_token"
    COOKIE_SECURE: bool = False  # True при работе по HTTPS
    COOKIE_SAMESITE: str = "lax"

    # Настройки S3-совместимого хранилища (SeaweedFS / AWS S3)
    S3_ENDPOINT_URL: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "s3admin"
    S3_SECRET_KEY: str = "s3adminsecret"
    S3_BUCKET_NAME: str = "draconis-contracts"
    S3_REGION_NAME: str = "us-east-1"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()