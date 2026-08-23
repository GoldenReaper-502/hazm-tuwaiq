import os

from pydantic import BaseModel

DEVELOPMENT_SECRET = "development-only-secret-change-before-production-2026-please"
PLACEHOLDER_SECRETS = {
    "",
    "change-me-in-production",
    "change-this-secret",
    "replace-with-a-random-64-character-secret-before-production",
    DEVELOPMENT_SECRET,
}


def resolve_secret_key() -> str:
    """يعيد سراً آمناً للتطوير ويرفض الإعدادات الضعيفة في الإنتاج."""
    environment = os.getenv("APP_ENV", "development").strip().lower()
    configured_secret = os.getenv("SECRET_KEY", "").strip()

    if environment in {"production", "prod"}:
        if configured_secret in PLACEHOLDER_SECRETS or len(configured_secret) < 32:
            raise RuntimeError(
                "SECRET_KEY must be a unique, non-placeholder value of at least 32 characters in production."
            )
        return configured_secret

    return configured_secret if len(configured_secret) >= 32 else DEVELOPMENT_SECRET


class Settings(BaseModel):
    app_name: str = "HAZM TUWAIQ HSE Platform"
    api_version: str = "v1"
    env: str = os.getenv("APP_ENV", "development")
    debug: bool = os.getenv("DEBUG", "false").lower() == "true"
    secret_key: str = resolve_secret_key()
    access_token_expire_minutes: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "120")
    )
    cors_origins: list[str] = [
        x.strip() for x in os.getenv("CORS_ORIGINS", "*").split(",")
    ]
    db_path: str = os.getenv("DB_PATH", "backend/platform/hse_demo.db")
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))


settings = Settings()
